# -*- coding: utf-8 -*-
"""Subsystem, shortcut, portal launch, session management, and overview dashboard services."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
from urllib.parse import quote

from sqlalchemy import func, select

from lnwork_cas.db.base import iso_or_none, utc_now
from lnwork_cas.db.database import Database
from lnwork_cas.db.models import (
    AuditLog,
    CasSession,
    CasSessionService,
    Subsystem,
    SubsystemShortcut,
    User,
)
from lnwork_cas.security.password import generate_token, hash_secret
from lnwork_cas.services import background
from lnwork_cas.services.asset_service import resolve_asset_url, validate_asset_reference
from lnwork_cas.services.audit_service import record_audit_in_session
from lnwork_cas.services.auth_service import compute_password_status, serialize_auth_user
from lnwork_cas.services.cas_service import (
    append_query_params,
    dispatch_slo_notifications,
    issue_service_ticket_in_session,
    normalize_service_url,
)
from lnwork_cas.services.config_service import (
    get_branding_in_session,
    get_security_policy_in_session,
    get_theme_config_in_session,
)
from lnwork_cas.services.errors import ServiceError


def _parse_optional_date(raw: Any) -> Optional[datetime]:
    if raw is None or raw == "":
        return None
    if not isinstance(raw, str):
        raise ServiceError("到期时间格式无效")
    text = raw.strip()
    if len(text) == 10:
        # YYYY-MM-DD -> end of that UTC day
        try:
            dt = datetime.strptime(text, "%Y-%m-%d").replace(hour=23, minute=59, second=59, tzinfo=timezone.utc)
            return dt
        except ValueError as exc:
            raise ServiceError("到期日期格式须为 YYYY-MM-DD") from exc
    try:
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        dt = datetime.fromisoformat(text)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError as exc:
        raise ServiceError("到期时间格式无效") from exc


def serialize_subsystem(sub: Subsystem, shortcut_count: int = 0) -> Dict[str, Any]:
    now = utc_now()
    expired = bool(sub.expires_at is not None and sub.expires_at < now)
    auth_state = "disabled" if sub.status != "active" else "expired" if expired else "active"
    return {
        "id": sub.id,
        "app_code": sub.app_code,
        "name": sub.name,
        "description": sub.description,
        "icon_url": sub.icon_url,
        "icon_resolved_url": resolve_asset_url(sub.icon_url, "icons"),
        "cas_callback_url": sub.cas_callback_url,
        "cas_login_url": sub.cas_login_url,
        "slo_url": sub.slo_url,
        "slo_enabled": bool(sub.slo_enabled),
        "app_secret_prefix": sub.app_secret_prefix,
        "expires_at": iso_or_none(sub.expires_at),
        "show_home": bool(sub.show_home),
        "sort_order": int(sub.sort_order),
        "status": sub.status,
        "auth_state": auth_state,
        "shortcut_count": shortcut_count,
        "created_by": sub.created_by,
        "created_at": iso_or_none(sub.created_at),
        "updated_at": iso_or_none(sub.updated_at),
    }


def serialize_shortcut(sc: SubsystemShortcut, subsystem_name: str = "") -> Dict[str, Any]:
    return {
        "id": sc.id,
        "subsystem_id": sc.subsystem_id,
        "subsystem_name": subsystem_name,
        "name": sc.name,
        "target_url": sc.target_url,
        "icon_url": sc.icon_url,
        "icon_resolved_url": resolve_asset_url(sc.icon_url, "icons"),
        "sort_order": int(sc.sort_order),
        "status": sc.status,
        "remark": sc.remark,
        "created_at": iso_or_none(sc.created_at),
        "updated_at": iso_or_none(sc.updated_at),
    }


def list_subsystems(
    db: Database,
    *,
    keyword: str = "",
    status: str = "",
) -> List[Dict[str, Any]]:
    with db.read_session() as s:
        stmt = select(Subsystem)
        filters = []
        kw = (keyword or "").strip()
        if kw:
            like = f"%{kw}%"
            filters.append(
                (Subsystem.name.ilike(like))
                | (Subsystem.app_code.ilike(like))
                | (Subsystem.cas_callback_url.ilike(like))
            )
        if status in {"active", "disabled"}:
            filters.append(Subsystem.status == status)
        if filters:
            stmt = stmt.where(*filters)
        rows = s.execute(stmt.order_by(Subsystem.sort_order.asc(), Subsystem.created_at.asc())).scalars().all()
        counts_rows = s.execute(
            select(SubsystemShortcut.subsystem_id, func.count(SubsystemShortcut.id)).group_by(
                SubsystemShortcut.subsystem_id
            )
        ).all()
        counts = {sub_id: int(cnt) for sub_id, cnt in counts_rows}
        return [serialize_subsystem(r, counts.get(r.id, 0)) for r in rows]


def create_subsystem(
    db: Database,
    payload: Dict[str, Any],
    *,
    actor_user_id: str,
    actor_username: str,
    client_ip: str = "",
    user_agent: str = "",
) -> Dict[str, Any]:
    app_code = str(payload.get("app_code") or "").strip().lower()
    if not app_code or len(app_code) < 2 or len(app_code) > 64:
        raise ServiceError("应用标识 (app_code) 长度须为 2–64 个字符")
    if not all(c.isalnum() or c in {"_", "-", "."} for c in app_code):
        raise ServiceError("应用标识仅支持字母、数字、下划线、短横线和点号")

    name = str(payload.get("name") or "").strip()
    if not name:
        raise ServiceError("子系统名称不能为空")

    callback_url = normalize_service_url(str(payload.get("cas_callback_url") or ""))
    if not callback_url:
        raise ServiceError("CAS 回调地址必须为合法的 http:// 或 https:// URL")

    slo_url_raw = str(payload.get("slo_url") or "").strip()
    slo_enabled = bool(payload.get("slo_enabled", False))
    slo_url = ""
    if slo_url_raw:
        slo_url = normalize_service_url(slo_url_raw)
        if not slo_url:
            raise ServiceError("单点登出 (SLO) 回调地址必须为合法的 http:// 或 https:// URL")
    if slo_enabled and not slo_url:
        raise ServiceError("启用单点登出 (SLO) 时必须填写 SLO 回调地址")

    expires_at = _parse_optional_date(payload.get("expires_at"))
    raw_secret = generate_token("cas_sec_", 24)
    now = utc_now()

    with db.session() as s:
        dup = s.execute(select(Subsystem).where(Subsystem.app_code == app_code)).scalar_one_or_none()
        if dup is not None:
            raise ServiceError(f"应用标识 {app_code} 已存在", status=409)

        sub = Subsystem(
            app_code=app_code,
            name=name[:128],
            description=str(payload.get("description") or "").strip(),
            icon_url=validate_asset_reference(str(payload.get("icon_url") or ""), "icons", field_label="子系统图标"),
            cas_callback_url=callback_url,
            cas_login_url=str(payload.get("cas_login_url") or "").strip()[:512],
            slo_url=slo_url,
            slo_enabled=slo_enabled,
            app_secret_hash=hash_secret(raw_secret),
            app_secret_prefix=raw_secret[:14],
            expires_at=expires_at,
            show_home=bool(payload.get("show_home", True)),
            sort_order=int(payload.get("sort_order", 100)),
            status="active" if payload.get("status", "active") != "disabled" else "disabled",
            created_by=actor_username,
            created_at=now,
            updated_at=now,
        )
        s.add(sub)
        s.flush()
        record_audit_in_session(
            s,
            action="subsystem.create",
            actor_user_id=actor_user_id,
            actor_username=actor_username,
            target_type="subsystem",
            target_id=sub.app_code,
            status="success",
            client_ip=client_ip,
            user_agent=user_agent,
            detail={"name": sub.name, "cas_callback_url": sub.cas_callback_url},
        )
        data = serialize_subsystem(sub, 0)

    return {"subsystem": data, "app_secret": raw_secret}


def update_subsystem(
    db: Database,
    subsystem_id: str,
    payload: Dict[str, Any],
    *,
    actor_user_id: str,
    actor_username: str,
    client_ip: str = "",
    user_agent: str = "",
) -> Dict[str, Any]:
    now = utc_now()
    with db.session() as s:
        sub = s.get(Subsystem, subsystem_id)
        if sub is None:
            raise ServiceError("子系统不存在", status=404)

        if "name" in payload:
            name = str(payload.get("name") or "").strip()
            if not name:
                raise ServiceError("子系统名称不能为空")
            sub.name = name[:128]
        if "description" in payload:
            sub.description = str(payload.get("description") or "").strip()
        if "icon_url" in payload:
            sub.icon_url = validate_asset_reference(str(payload.get("icon_url") or ""), "icons", field_label="子系统图标")
        if "cas_callback_url" in payload:
            cb = normalize_service_url(str(payload.get("cas_callback_url") or ""))
            if not cb:
                raise ServiceError("CAS 回调地址必须为合法的 http:// 或 https:// URL")
            sub.cas_callback_url = cb
        if "cas_login_url" in payload:
            sub.cas_login_url = str(payload.get("cas_login_url") or "").strip()[:512]
        if "slo_url" in payload:
            raw_slo = str(payload.get("slo_url") or "").strip()
            if raw_slo:
                norm_slo = normalize_service_url(raw_slo)
                if not norm_slo:
                    raise ServiceError("单点登出 (SLO) 回调地址无效")
                sub.slo_url = norm_slo
            else:
                sub.slo_url = ""
        if "slo_enabled" in payload:
            sub.slo_enabled = bool(payload["slo_enabled"])
        if sub.slo_enabled and not sub.slo_url:
            raise ServiceError("启用单点登出 (SLO) 时必须填写 SLO 回调地址")
        if "expires_at" in payload:
            sub.expires_at = _parse_optional_date(payload.get("expires_at"))
        if "show_home" in payload:
            sub.show_home = bool(payload["show_home"])
        if "sort_order" in payload:
            sub.sort_order = int(payload["sort_order"])
        if "status" in payload:
            st = str(payload["status"]).strip()
            if st not in {"active", "disabled"}:
                raise ServiceError("无效的子系统状态")
            sub.status = st

        sub.updated_at = now
        sc_count = int(
            s.execute(
                select(func.count()).select_from(SubsystemShortcut).where(SubsystemShortcut.subsystem_id == sub.id)
            ).scalar_one()
            or 0
        )
        record_audit_in_session(
            s,
            action="subsystem.update",
            actor_user_id=actor_user_id,
            actor_username=actor_username,
            target_type="subsystem",
            target_id=sub.app_code,
            status="success",
            client_ip=client_ip,
            user_agent=user_agent,
            detail={"name": sub.name, "status": sub.status},
        )
        return serialize_subsystem(sub, sc_count)


def rotate_subsystem_secret(
    db: Database,
    subsystem_id: str,
    *,
    actor_user_id: str,
    actor_username: str,
    client_ip: str = "",
    user_agent: str = "",
) -> Dict[str, Any]:
    raw_secret = generate_token("cas_sec_", 24)
    now = utc_now()
    with db.session() as s:
        sub = s.get(Subsystem, subsystem_id)
        if sub is None:
            raise ServiceError("子系统不存在", status=404)
        sub.app_secret_hash = hash_secret(raw_secret)
        sub.app_secret_prefix = raw_secret[:14]
        sub.updated_at = now
        record_audit_in_session(
            s,
            action="subsystem.rotate_secret",
            actor_user_id=actor_user_id,
            actor_username=actor_username,
            target_type="subsystem",
            target_id=sub.app_code,
            status="success",
            client_ip=client_ip,
            user_agent=user_agent,
        )
    return {"app_code": sub.app_code, "app_secret": raw_secret, "app_secret_prefix": raw_secret[:14]}


def delete_subsystem(
    db: Database,
    subsystem_id: str,
    *,
    actor_user_id: str,
    actor_username: str,
    client_ip: str = "",
    user_agent: str = "",
) -> Dict[str, Any]:
    with db.session() as s:
        sub = s.get(Subsystem, subsystem_id)
        if sub is None:
            raise ServiceError("子系统不存在", status=404)
        code = sub.app_code
        s.delete(sub)
        record_audit_in_session(
            s,
            action="subsystem.delete",
            actor_user_id=actor_user_id,
            actor_username=actor_username,
            target_type="subsystem",
            target_id=code,
            status="success",
            client_ip=client_ip,
            user_agent=user_agent,
        )
    return {"deleted": True}


def list_shortcuts(db: Database, *, subsystem_id: str = "") -> List[Dict[str, Any]]:
    with db.read_session() as s:
        subs = {sub.id: sub.name for sub in s.execute(select(Subsystem)).scalars().all()}
        stmt = select(SubsystemShortcut)
        if subsystem_id:
            stmt = stmt.where(SubsystemShortcut.subsystem_id == subsystem_id.strip())
        rows = (
            s.execute(stmt.order_by(SubsystemShortcut.sort_order.asc(), SubsystemShortcut.created_at.asc()))
            .scalars()
            .all()
        )
        return [serialize_shortcut(r, subs.get(r.subsystem_id, "")) for r in rows]


def create_shortcut(
    db: Database,
    payload: Dict[str, Any],
    *,
    actor_user_id: str,
    actor_username: str,
    client_ip: str = "",
    user_agent: str = "",
) -> Dict[str, Any]:
    subsystem_id = str(payload.get("subsystem_id") or "").strip()
    name = str(payload.get("name") or "").strip()
    target_url = str(payload.get("target_url") or "").strip()
    if not subsystem_id or not name or not target_url:
        raise ServiceError("所属子系统、快捷名称和目标路径不能为空")
    now = utc_now()
    with db.session() as s:
        sub = s.get(Subsystem, subsystem_id)
        if sub is None:
            raise ServiceError("所属子系统不存在", status=404)
        sc = SubsystemShortcut(
            subsystem_id=sub.id,
            name=name[:64],
            target_url=target_url[:512],
            icon_url=validate_asset_reference(str(payload.get("icon_url") or ""), "icons", field_label="快捷菜单图标"),
            sort_order=int(payload.get("sort_order", 100)),
            status="active" if payload.get("status", "active") != "disabled" else "disabled",
            remark=str(payload.get("remark") or "").strip()[:256],
            created_at=now,
            updated_at=now,
        )
        s.add(sc)
        s.flush()
        record_audit_in_session(
            s,
            action="shortcut.create",
            actor_user_id=actor_user_id,
            actor_username=actor_username,
            target_type="shortcut",
            target_id=sc.id,
            status="success",
            client_ip=client_ip,
            user_agent=user_agent,
            detail={"subsystem_code": sub.app_code, "name": sc.name},
        )
        return serialize_shortcut(sc, sub.name)


def update_shortcut(
    db: Database,
    shortcut_id: str,
    payload: Dict[str, Any],
    *,
    actor_user_id: str,
    actor_username: str,
    client_ip: str = "",
    user_agent: str = "",
) -> Dict[str, Any]:
    now = utc_now()
    with db.session() as s:
        sc = s.get(SubsystemShortcut, shortcut_id)
        if sc is None:
            raise ServiceError("快捷菜单不存在", status=404)
        if "name" in payload:
            name = str(payload.get("name") or "").strip()
            if not name:
                raise ServiceError("快捷名称不能为空")
            sc.name = name[:64]
        if "target_url" in payload:
            url = str(payload.get("target_url") or "").strip()
            if not url:
                raise ServiceError("目标路径不能为空")
            sc.target_url = url[:512]
        if "icon_url" in payload:
            sc.icon_url = validate_asset_reference(str(payload.get("icon_url") or ""), "icons", field_label="快捷菜单图标")
        if "sort_order" in payload:
            sc.sort_order = int(payload["sort_order"])
        if "status" in payload:
            st = str(payload["status"]).strip()
            if st not in {"active", "disabled"}:
                raise ServiceError("无效的状态")
            sc.status = st
        if "remark" in payload:
            sc.remark = str(payload.get("remark") or "").strip()[:256]
        sc.updated_at = now
        sub = s.get(Subsystem, sc.subsystem_id)
        record_audit_in_session(
            s,
            action="shortcut.update",
            actor_user_id=actor_user_id,
            actor_username=actor_username,
            target_type="shortcut",
            target_id=sc.id,
            status="success",
            client_ip=client_ip,
            user_agent=user_agent,
            detail={"name": sc.name},
        )
        return serialize_shortcut(sc, sub.name if sub else "")


def delete_shortcut(
    db: Database,
    shortcut_id: str,
    *,
    actor_user_id: str,
    actor_username: str,
    client_ip: str = "",
    user_agent: str = "",
) -> Dict[str, Any]:
    with db.session() as s:
        sc = s.get(SubsystemShortcut, shortcut_id)
        if sc is None:
            raise ServiceError("快捷菜单不存在", status=404)
        name = sc.name
        s.delete(sc)
        record_audit_in_session(
            s,
            action="shortcut.delete",
            actor_user_id=actor_user_id,
            actor_username=actor_username,
            target_type="shortcut",
            target_id=shortcut_id,
            status="success",
            client_ip=client_ip,
            user_agent=user_agent,
            detail={"name": name},
        )
    return {"deleted": True}


def get_portal_overview(db: Database, user_id: str) -> Dict[str, Any]:
    now = utc_now()
    with db.read_session() as s:
        user = s.get(User, user_id)
        if user is None:
            raise ServiceError("用户不存在", status=404)
        policy = get_security_policy_in_session(s)
        branding = get_branding_in_session(s)
        theme_cfg = get_theme_config_in_session(s)
        subs = (
            s.execute(
                select(Subsystem)
                .where(Subsystem.status == "active", Subsystem.show_home.is_(True))
                .order_by(Subsystem.sort_order.asc(), Subsystem.created_at.asc())
            )
            .scalars()
            .all()
        )
        active_subs = [sub for sub in subs if sub.expires_at is None or sub.expires_at >= now]
        sub_ids = [sub.id for sub in active_subs]
        shortcuts_by_sub: Dict[str, List[Dict[str, Any]]] = {sid: [] for sid in sub_ids}
        if sub_ids:
            sc_rows = (
                s.execute(
                    select(SubsystemShortcut)
                    .where(
                        SubsystemShortcut.subsystem_id.in_(sub_ids),
                        SubsystemShortcut.status == "active",
                    )
                    .order_by(SubsystemShortcut.sort_order.asc(), SubsystemShortcut.created_at.asc())
                )
                .scalars()
                .all()
            )
            for sc in sc_rows:
                shortcuts_by_sub.setdefault(sc.subsystem_id, []).append(
                    {
                        "id": sc.id,
                        "subsystem_id": sc.subsystem_id,
                        "name": sc.name,
                        "target_url": sc.target_url,
                        "icon_url": resolve_asset_url(sc.icon_url, "icons"),
                        "remark": sc.remark,
                    }
                )

        subsystems_out = []
        for sub in active_subs:
            service_param = sub.cas_callback_url
            if sub.cas_login_url:
                service_param = append_query_params(service_param, {"redirect_url": sub.cas_login_url})
            subsystems_out.append(
                {
                    "id": sub.id,
                    "app_code": sub.app_code,
                    "name": sub.name,
                    "description": sub.description,
                    "icon_url": resolve_asset_url(sub.icon_url, "icons"),
                    "cas_entry_url": f"/cas/login?service={quote(service_param, safe='')}",
                    "shortcuts": shortcuts_by_sub.get(sub.id, []),
                }
            )

        return {
            "user": serialize_auth_user(user, policy),
            "branding": branding,
            "theme": {
                "active_theme": theme_cfg["active_theme"],
                "login_bg_url": theme_cfg["login_bg_url"],
                "login_bg_type": theme_cfg["login_bg_type"],
                "portal_bg_url": theme_cfg["portal_bg_url"],
                "portal_bg_type": theme_cfg["portal_bg_type"],
            },
            "subsystems": subsystems_out,
        }


def launch_subsystem(
    db: Database,
    *,
    cas_session: CasSession,
    user_id: str,
    subsystem_id: str,
    shortcut_id: Optional[str] = None,
    client_ip: str = "",
    user_agent: str = "",
) -> Dict[str, Any]:
    now = utc_now()
    with db.session() as s:
        user = s.get(User, user_id)
        sess = s.get(CasSession, cas_session.id)
        if user is None or sess is None or sess.revoked_at is not None or sess.expires_at <= now:
            raise ServiceError("登录会话已失效", status=401)
        sub = s.get(Subsystem, subsystem_id)
        if sub is None or sub.status != "active":
            raise ServiceError("目标子系统不可用", status=404)
        if sub.expires_at is not None and sub.expires_at < now:
            raise ServiceError("目标子系统授权已到期", status=403)

        target_url = sub.cas_callback_url
        if shortcut_id:
            sc = s.get(SubsystemShortcut, shortcut_id)
            if sc is None or sc.subsystem_id != sub.id or sc.status != "active":
                raise ServiceError("快捷菜单不存在或已停用", status=404)
            target_url = append_query_params(target_url, {"redirect_url": sc.target_url})
        elif sub.cas_login_url:
            target_url = append_query_params(target_url, {"redirect_url": sub.cas_login_url})

        ticket = issue_service_ticket_in_session(
            s,
            cas_session=sess,
            user=user,
            subsystem=sub,
            service_url=target_url,
            renew=False,
            client_ip=client_ip,
            user_agent=user_agent,
        )
        return {"redirect_url": append_query_params(target_url, {"ticket": ticket})}


def list_active_sessions(
    db: Database,
    *,
    page: int = 1,
    page_size: int = 20,
    keyword: str = "",
    status: str = "active",
    current_session_id: str = "",
) -> Dict[str, Any]:
    page = max(1, int(page))
    page_size = max(1, min(int(page_size), 100))
    now = utc_now()
    status_filter = (status or "active").strip().lower()
    with db.read_session() as s:
        stmt = (
            select(CasSession, User)
            .join(User, CasSession.user_id == User.id)
            .where(CasSession.token_type == "sso")
        )
        if status_filter == "active":
            stmt = stmt.where(CasSession.revoked_at.is_(None), CasSession.expires_at > now)
        elif status_filter == "expired":
            stmt = stmt.where(CasSession.revoked_at.is_(None), CasSession.expires_at <= now)
        elif status_filter == "revoked":
            stmt = stmt.where(CasSession.revoked_at.is_not(None))
        # "all" -> no state filter

        kw = (keyword or "").strip()
        if kw:
            like = f"%{kw}%"
            stmt = stmt.where(
                (CasSession.id.ilike(like))
                | (User.username.ilike(like))
                | (User.display_name.ilike(like))
                | (CasSession.client_ip.ilike(like))
            )
        rows = s.execute(stmt.order_by(CasSession.last_seen_at.desc())).all()
        total = len(rows)
        page_rows = rows[(page - 1) * page_size : page * page_size]

        session_ids = [r[0].id for r in page_rows]
        svc_counts: Dict[str, int] = {}
        if session_ids:
            cnt_rows = s.execute(
                select(CasSessionService.session_id, func.count(CasSessionService.id))
                .where(CasSessionService.session_id.in_(session_ids))
                .group_by(CasSessionService.session_id)
            ).all()
            svc_counts = {sid: int(c) for sid, c in cnt_rows}

        items = []
        for sess, user in page_rows:
            if sess.revoked_at is not None:
                state = "revoked"
                remaining_seconds = 0
            elif sess.expires_at <= now:
                state = "expired"
                remaining_seconds = 0
            else:
                state = "active"
                remaining_seconds = max(0, int((sess.expires_at - now).total_seconds()))
            items.append(
                {
                    "id": sess.id,
                    "user_id": user.id,
                    "username": user.username,
                    "display_name": user.display_name or user.username,
                    "state": state,
                    "is_current": bool(current_session_id and sess.id == current_session_id),
                    "remember_me": bool(sess.remember_me),
                    "client_ip": sess.client_ip,
                    "user_agent": sess.user_agent,
                    "service_count": svc_counts.get(sess.id, 0),
                    "remaining_seconds": remaining_seconds,
                    "created_at": iso_or_none(sess.created_at),
                    "last_seen_at": iso_or_none(sess.last_seen_at),
                    "expires_at": iso_or_none(sess.expires_at),
                    "revoked_at": iso_or_none(sess.revoked_at),
                }
            )
    return {"items": items, "total": total, "page": page, "page_size": page_size}


def revoke_session_by_id(
    db: Database,
    session_id: str,
    *,
    actor_user_id: str,
    actor_username: str,
    client_ip: str = "",
    user_agent: str = "",
) -> Dict[str, Any]:
    now = utc_now()
    slo_targets: List[tuple[str, str]] = []
    with db.session() as s:
        sess = s.get(CasSession, session_id)
        if sess is None:
            raise ServiceError("会话不存在", status=404)
        sess.revoked_at = now
        services = (
            s.execute(select(CasSessionService).where(CasSessionService.session_id == sess.id))
            .scalars()
            .all()
        )
        for svc in services:
            if svc.slo_url:
                slo_targets.append((svc.slo_url, svc.ticket))
        record_audit_in_session(
            s,
            action="session.revoke",
            actor_user_id=actor_user_id,
            actor_username=actor_username,
            target_type="session",
            target_id=sess.id,
            status="success",
            client_ip=client_ip,
            user_agent=user_agent,
        )
    slo = dispatch_slo_notifications(slo_targets) if slo_targets else {"sent": 0, "failed": 0}
    return {"revoked": True, "slo": slo}


def get_admin_overview(db: Database) -> Dict[str, Any]:
    now = utc_now()
    since_24h = now - timedelta(hours=24)
    with db.read_session() as s:
        policy = get_security_policy_in_session(s)
        users = s.execute(select(User)).scalars().all()
        total_users = len(users)
        active_users = 0
        locked_users = 0
        temp_pwd_users = 0
        expired_pwd_users = 0
        expiring_pwd_users = 0
        for u in users:
            if u.status == "active":
                active_users += 1
            st = compute_password_status(u, policy, now)
            if st["locked"]:
                locked_users += 1
            if st["is_temp_password"]:
                temp_pwd_users += 1
            if st["password_expired"]:
                expired_pwd_users += 1
            elif st["password_expiring_soon"]:
                expiring_pwd_users += 1

        subsystems = s.execute(select(Subsystem)).scalars().all()
        total_subsystems = len(subsystems)
        active_subsystems = sum(
            1 for sub in subsystems if sub.status == "active" and (sub.expires_at is None or sub.expires_at >= now)
        )
        expired_subsystems = sum(
            1 for sub in subsystems if sub.status == "active" and sub.expires_at is not None and sub.expires_at < now
        )

        active_sessions = int(
            s.execute(
                select(func.count())
                .select_from(CasSession)
                .where(
                    CasSession.token_type == "sso",
                    CasSession.revoked_at.is_(None),
                    CasSession.expires_at > now,
                )
            ).scalar_one()
            or 0
        )

        login_success_24h = int(
            s.execute(
                select(func.count())
                .select_from(AuditLog)
                .where(
                    AuditLog.action == "auth.login",
                    AuditLog.status == "success",
                    AuditLog.created_at >= since_24h,
                )
            ).scalar_one()
            or 0
        )
        login_failure_24h = int(
            s.execute(
                select(func.count())
                .select_from(AuditLog)
                .where(
                    AuditLog.action.in_(["auth.login", "auth.account_locked"]),
                    AuditLog.status == "failure",
                    AuditLog.created_at >= since_24h,
                )
            ).scalar_one()
            or 0
        )

    return {
        "users": {
            "total": total_users,
            "active": active_users,
            "disabled": total_users - active_users,
            "locked": locked_users,
            "temp_password": temp_pwd_users,
            "password_expired": expired_pwd_users,
            "password_expiring_soon": expiring_pwd_users,
        },
        "subsystems": {
            "total": total_subsystems,
            "active": active_subsystems,
            "expired": expired_subsystems,
            "disabled": total_subsystems - active_subsystems - expired_subsystems,
        },
        "sessions": {
            "active": active_sessions,
        },
        "auth_24h": {
            "success": login_success_24h,
            "failure": login_failure_24h,
        },
        "background": background.status(),
    }

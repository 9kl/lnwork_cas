# -*- coding: utf-8 -*-
"""Admin user management service with dynamic temporary password lifecycle."""

from __future__ import annotations

from datetime import timedelta
from typing import Any, Dict, List, Optional

from sqlalchemy import func, select, update

from lnwork_cas.db.base import iso_or_none, utc_now
from lnwork_cas.db.database import Database
from lnwork_cas.db.models import CasSession, PasswordHistory, User
from lnwork_cas.security.password import generate_dynamic_password, hash_password
from lnwork_cas.services.audit_service import record_audit_in_session
from lnwork_cas.services.auth_service import compute_password_status
from lnwork_cas.services.config_service import get_security_policy_in_session
from lnwork_cas.services.errors import ServiceError


def serialize_admin_user(user: User, policy: Dict[str, int]) -> Dict[str, Any]:
    pwd_status = compute_password_status(user, policy)
    return {
        "id": user.id,
        "username": user.username,
        "display_name": user.display_name,
        "phone": user.phone,
        "email": user.email,
        "department": user.department,
        "job_title": user.job_title,
        "is_super_admin": bool(user.is_super_admin),
        "status": user.status,
        "password_never_expires": bool(user.password_never_expires),
        "failed_login_count": int(user.failed_login_count),
        "remark": user.remark,
        "last_login_at": iso_or_none(user.last_login_at),
        "last_login_ip": user.last_login_ip,
        "created_at": iso_or_none(user.created_at),
        "updated_at": iso_or_none(user.updated_at),
        "security": pwd_status,
    }


def list_users(
    db: Database,
    *,
    page: int = 1,
    page_size: int = 20,
    keyword: str = "",
    status: str = "",
    security_filter: str = "",
) -> Dict[str, Any]:
    page = max(1, int(page))
    page_size = max(1, min(int(page_size), 100))
    now = utc_now()

    with db.read_session() as s:
        policy = get_security_policy_in_session(s)
        stmt = select(User)
        filters = []
        kw = (keyword or "").strip()
        if kw:
            like = f"%{kw}%"
            filters.append(
                (User.username.ilike(like))
                | (User.display_name.ilike(like))
                | (User.phone.ilike(like))
                | (User.email.ilike(like))
                | (User.department.ilike(like))
            )
        if status in {"active", "disabled"}:
            filters.append(User.status == status)
        if security_filter == "locked":
            filters.append(User.locked_until.is_not(None) & (User.locked_until > now))
        elif security_filter == "temp_password":
            filters.append(User.is_temp_password.is_(True))
        elif security_filter == "must_change":
            filters.append(User.must_change_password.is_(True))

        if filters:
            stmt = stmt.where(*filters)

        rows = s.execute(stmt.order_by(User.created_at.desc())).scalars().all()
        serialized = [serialize_admin_user(u, policy) for u in rows]

        if security_filter == "password_expired":
            serialized = [u for u in serialized if u["security"]["password_expired"]]
        elif security_filter == "password_expiring":
            serialized = [u for u in serialized if u["security"]["password_expiring_soon"]]

        total = len(serialized)
        start = (page - 1) * page_size
        items = serialized[start : start + page_size]

    return {"items": items, "total": total, "page": page, "page_size": page_size}


def create_user(
    db: Database,
    payload: Dict[str, Any],
    *,
    actor_user_id: str,
    actor_username: str,
    client_ip: str = "",
    user_agent: str = "",
) -> Dict[str, Any]:
    username = str(payload.get("username") or "").strip().lower()
    if not username or len(username) < 2 or len(username) > 64:
        raise ServiceError("登录账号长度须为 2–64 个字符")
    if not all(c.isalnum() or c in {"_", "-", "."} for c in username):
        raise ServiceError("登录账号仅支持字母、数字、下划线、短横线和点号")

    display_name = str(payload.get("display_name") or "").strip()
    if not display_name:
        raise ServiceError("姓名不能为空")

    phone = str(payload.get("phone") or "").strip()
    email = str(payload.get("email") or "").strip()
    department = str(payload.get("department") or "").strip()
    job_title = str(payload.get("job_title") or "").strip()
    remark = str(payload.get("remark") or "").strip()
    is_super_admin = bool(payload.get("is_super_admin", False))
    password_never_expires = bool(payload.get("password_never_expires", False))
    ttl_hours_override = payload.get("temp_password_ttl_hours")

    now = utc_now()
    with db.session() as s:
        policy = get_security_policy_in_session(s)
        exists = s.execute(select(User).where(User.username == username)).scalar_one_or_none()
        if exists is not None:
            raise ServiceError(f"登录账号 {username} 已存在", status=409)

        ttl_hours = _resolve_temp_ttl_hours(ttl_hours_override, policy["temp_password_ttl_hours"])
        temp_password = generate_dynamic_password(policy["temp_password_length"])
        pwd_hash = hash_password(temp_password)
        temp_expires_at = now + timedelta(hours=ttl_hours)

        user = User(
            username=username,
            display_name=display_name[:128],
            password_hash=pwd_hash,
            phone=phone[:32],
            email=email[:128],
            department=department[:128],
            job_title=job_title[:128],
            is_super_admin=is_super_admin,
            status="active",
            must_change_password=True,
            is_temp_password=True,
            temp_password_expires_at=temp_expires_at,
            password_changed_at=now,
            password_never_expires=password_never_expires,
            remark=remark,
            created_at=now,
            updated_at=now,
        )
        s.add(user)
        s.flush()
        s.add(PasswordHistory(user_id=user.id, password_hash=pwd_hash, created_at=now))

        record_audit_in_session(
            s,
            action="user.create",
            actor_user_id=actor_user_id,
            actor_username=actor_username,
            target_type="user",
            target_id=user.id,
            status="success",
            client_ip=client_ip,
            user_agent=user_agent,
            detail={
                "username": user.username,
                "is_super_admin": is_super_admin,
                "temp_password_ttl_hours": ttl_hours,
            },
        )
        user_data = serialize_admin_user(user, policy)

    return {
        "user": user_data,
        "temp_password": temp_password,
        "temp_password_expires_at": iso_or_none(temp_expires_at),
        "temp_password_ttl_hours": ttl_hours,
    }


def update_user(
    db: Database,
    user_id: str,
    payload: Dict[str, Any],
    *,
    actor_user_id: str,
    actor_username: str,
    client_ip: str = "",
    user_agent: str = "",
) -> Dict[str, Any]:
    now = utc_now()
    with db.session() as s:
        policy = get_security_policy_in_session(s)
        user = s.get(User, user_id)
        if user is None:
            raise ServiceError("用户不存在", status=404)

        next_admin = bool(payload["is_super_admin"]) if "is_super_admin" in payload else user.is_super_admin
        next_status = str(payload["status"]).strip() if "status" in payload else user.status
        if next_status not in {"active", "disabled"}:
            raise ServiceError("无效的用户状态")

        if user.is_super_admin and (not next_admin or next_status != "active"):
            other_admins = int(
                s.execute(
                    select(func.count())
                    .select_from(User)
                    .where(
                        User.is_super_admin.is_(True),
                        User.status == "active",
                        User.id != user.id,
                    )
                ).scalar_one()
                or 0
            )
            if other_admins == 0:
                raise ServiceError("系统至少需要保留一名启用状态的超级管理员", status=400)

        for field, max_len in [
            ("display_name", 128),
            ("phone", 32),
            ("email", 128),
            ("department", 128),
            ("job_title", 128),
            ("remark", 1000),
        ]:
            if field in payload:
                val = str(payload.get(field) or "").strip()
                if field == "display_name" and not val:
                    raise ServiceError("姓名不能为空")
                setattr(user, field, val[:max_len])

        if "password_never_expires" in payload:
            user.password_never_expires = bool(payload["password_never_expires"])

        was_active = user.status == "active"
        user.is_super_admin = next_admin
        user.status = next_status
        user.updated_at = now

        # Disabling a user immediately revokes all active SSO sessions
        if was_active and next_status == "disabled":
            s.execute(
                update(CasSession)
                .where(CasSession.user_id == user.id, CasSession.revoked_at.is_(None))
                .values(revoked_at=now)
            )

        record_audit_in_session(
            s,
            action="user.update",
            actor_user_id=actor_user_id,
            actor_username=actor_username,
            target_type="user",
            target_id=user.id,
            status="success",
            client_ip=client_ip,
            user_agent=user_agent,
            detail={"username": user.username, "status": user.status, "is_super_admin": user.is_super_admin},
        )
        return serialize_admin_user(user, policy)


def reset_user_password(
    db: Database,
    user_id: str,
    payload: Dict[str, Any],
    *,
    actor_user_id: str,
    actor_username: str,
    client_ip: str = "",
    user_agent: str = "",
) -> Dict[str, Any]:
    """Reset user password to a fresh dynamic one-time password with configurable TTL."""
    now = utc_now()
    ttl_hours_override = payload.get("temp_password_ttl_hours") if isinstance(payload, dict) else None
    with db.session() as s:
        policy = get_security_policy_in_session(s)
        user = s.get(User, user_id)
        if user is None:
            raise ServiceError("用户不存在", status=404)

        ttl_hours = _resolve_temp_ttl_hours(ttl_hours_override, policy["temp_password_ttl_hours"])
        temp_password = generate_dynamic_password(policy["temp_password_length"])
        pwd_hash = hash_password(temp_password)
        temp_expires_at = now + timedelta(hours=ttl_hours)

        user.password_hash = pwd_hash
        user.must_change_password = True
        user.is_temp_password = True
        user.temp_password_expires_at = temp_expires_at
        user.password_changed_at = now
        user.failed_login_count = 0
        user.locked_until = None
        user.updated_at = now

        # Revoke all active sessions on password reset
        s.execute(
            update(CasSession)
            .where(CasSession.user_id == user.id, CasSession.revoked_at.is_(None))
            .values(revoked_at=now)
        )

        record_audit_in_session(
            s,
            action="user.reset_password",
            actor_user_id=actor_user_id,
            actor_username=actor_username,
            target_type="user",
            target_id=user.id,
            status="success",
            client_ip=client_ip,
            user_agent=user_agent,
            detail={"username": user.username, "temp_password_ttl_hours": ttl_hours},
        )
        user_data = serialize_admin_user(user, policy)

    return {
        "user": user_data,
        "temp_password": temp_password,
        "temp_password_expires_at": iso_or_none(temp_expires_at),
        "temp_password_ttl_hours": ttl_hours,
    }


def unlock_user(
    db: Database,
    user_id: str,
    *,
    actor_user_id: str,
    actor_username: str,
    client_ip: str = "",
    user_agent: str = "",
) -> Dict[str, Any]:
    now = utc_now()
    with db.session() as s:
        policy = get_security_policy_in_session(s)
        user = s.get(User, user_id)
        if user is None:
            raise ServiceError("用户不存在", status=404)
        user.failed_login_count = 0
        user.locked_until = None
        user.updated_at = now
        record_audit_in_session(
            s,
            action="user.unlock",
            actor_user_id=actor_user_id,
            actor_username=actor_username,
            target_type="user",
            target_id=user.id,
            status="success",
            client_ip=client_ip,
            user_agent=user_agent,
            detail={"username": user.username},
        )
        return serialize_admin_user(user, policy)


def force_password_change(
    db: Database,
    user_id: str,
    *,
    actor_user_id: str,
    actor_username: str,
    client_ip: str = "",
    user_agent: str = "",
) -> Dict[str, Any]:
    now = utc_now()
    with db.session() as s:
        policy = get_security_policy_in_session(s)
        user = s.get(User, user_id)
        if user is None:
            raise ServiceError("用户不存在", status=404)
        user.must_change_password = True
        user.updated_at = now
        s.execute(
            update(CasSession)
            .where(CasSession.user_id == user.id, CasSession.revoked_at.is_(None))
            .values(revoked_at=now)
        )
        record_audit_in_session(
            s,
            action="user.force_password_change",
            actor_user_id=actor_user_id,
            actor_username=actor_username,
            target_type="user",
            target_id=user.id,
            status="success",
            client_ip=client_ip,
            user_agent=user_agent,
            detail={"username": user.username},
        )
        return serialize_admin_user(user, policy)


def revoke_user_sessions(
    db: Database,
    user_id: str,
    *,
    actor_user_id: str,
    actor_username: str,
    client_ip: str = "",
    user_agent: str = "",
) -> Dict[str, Any]:
    now = utc_now()
    with db.session() as s:
        user = s.get(User, user_id)
        if user is None:
            raise ServiceError("用户不存在", status=404)
        res = s.execute(
            update(CasSession)
            .where(CasSession.user_id == user.id, CasSession.revoked_at.is_(None))
            .values(revoked_at=now)
        )
        count = int(res.rowcount or 0)
        record_audit_in_session(
            s,
            action="user.revoke_sessions",
            actor_user_id=actor_user_id,
            actor_username=actor_username,
            target_type="user",
            target_id=user.id,
            status="success",
            client_ip=client_ip,
            user_agent=user_agent,
            detail={"username": user.username, "revoked_count": count},
        )
    return {"revoked_count": count}


def delete_user(
    db: Database,
    user_id: str,
    *,
    actor_user_id: str,
    actor_username: str,
    client_ip: str = "",
    user_agent: str = "",
) -> Dict[str, Any]:
    if user_id == actor_user_id:
        raise ServiceError("不能删除当前登录的管理员账号", status=400)
    with db.session() as s:
        user = s.get(User, user_id)
        if user is None:
            raise ServiceError("用户不存在", status=404)
        if user.is_super_admin and user.status == "active":
            other_admins = int(
                s.execute(
                    select(func.count())
                    .select_from(User)
                    .where(User.is_super_admin.is_(True), User.status == "active", User.id != user.id)
                ).scalar_one()
                or 0
            )
            if other_admins == 0:
                raise ServiceError("不能删除最后一名活跃超级管理员", status=400)
        username = user.username
        s.delete(user)
        record_audit_in_session(
            s,
            action="user.delete",
            actor_user_id=actor_user_id,
            actor_username=actor_username,
            target_type="user",
            target_id=user_id,
            status="success",
            client_ip=client_ip,
            user_agent=user_agent,
            detail={"username": username},
        )
    return {"deleted": True}


def _resolve_temp_ttl_hours(override: Any, default_hours: int) -> int:
    if override is None or override == "":
        return default_hours
    if isinstance(override, bool) or not isinstance(override, int) or not 1 <= override <= 168:
        raise ServiceError("动态临时密码有效期须为 1–168 小时的整数")
    return override

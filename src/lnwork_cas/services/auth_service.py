# -*- coding: utf-8 -*-
"""Authentication, password lifecycle enforcement, captcha, lockout, and SSO session service."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from lnwork_cas.config import conf
from lnwork_cas.db.base import iso_or_none, utc_now
from lnwork_cas.db.database import Database
from lnwork_cas.db.models import (
    CaptchaChallenge,
    CasSession,
    CasSessionService,
    LoginAttempt,
    PasswordHistory,
    Subsystem,
    User,
)
from lnwork_cas.security.captcha import generate_captcha
from lnwork_cas.security.password import (
    DUMMY_PASSWORD_HASH,
    generate_token,
    hash_password,
    hash_secret,
    is_password_reused,
    validate_password_complexity,
    verify_password,
)
from lnwork_cas.security.sm2 import Sm2Cipher, Sm2Error
from lnwork_cas.services.audit_service import record_audit_in_session
from lnwork_cas.services.cas_service import (
    append_query_params,
    dispatch_slo_notifications,
    find_authorized_subsystem,
    issue_service_ticket_in_session,
)
from lnwork_cas.services.config_service import get_cas_policy_in_session, get_security_policy_in_session
from lnwork_cas.services.errors import ServiceError


def _get_sm2_cipher() -> Optional[Sm2Cipher]:
    if not conf.sm2_enabled:
        return None
    return Sm2Cipher(conf.sm2_public_key, conf.sm2_private_key)


def decrypt_sensitive_field(value: Any, *, encrypted: bool) -> str:
    if not isinstance(value, str):
        raise ServiceError("请求字段格式无效", status=400)
    if encrypted:
        cipher = _get_sm2_cipher()
        if cipher is None:
            raise ServiceError("服务端未启用 SM2 解密", status=400)
        try:
            return cipher.decrypt(value)
        except Sm2Error as exc:
            raise ServiceError(f"凭据解密失败：{exc}", status=400) from exc
    if conf.sm2_enabled:
        raise ServiceError("服务端要求使用 SM2 加密传输凭据", status=400)
    return value


def compute_password_status(user: User, policy: Dict[str, int], now: Optional[datetime] = None) -> Dict[str, Any]:
    now = now or utc_now()
    max_age_days = int(policy["password_max_age_days"])
    warn_days = int(policy["password_warn_days"])

    temp_expired = bool(
        user.is_temp_password
        and user.temp_password_expires_at is not None
        and now > user.temp_password_expires_at
    )

    password_expires_at: Optional[datetime] = None
    password_expired = False
    days_until_expiry: Optional[int] = None
    password_expiring_soon = False

    if not user.password_never_expires and max_age_days > 0:
        password_expires_at = user.password_changed_at + timedelta(days=max_age_days)
        delta_seconds = (password_expires_at - now).total_seconds()
        if delta_seconds <= 0:
            password_expired = True
            days_until_expiry = 0
        else:
            days_until_expiry = max(1, int((delta_seconds + 86399) // 86400))
            if warn_days > 0 and days_until_expiry <= warn_days:
                password_expiring_soon = True

    locked = bool(user.locked_until is not None and user.locked_until > now)
    must_change_reason = ""
    if user.is_temp_password:
        must_change_reason = "temp_password"
    elif user.must_change_password:
        must_change_reason = "first_login"
    elif password_expired:
        must_change_reason = "password_expired"

    return {
        "must_change_password": bool(user.must_change_password or user.is_temp_password or password_expired),
        "must_change_reason": must_change_reason,
        "is_temp_password": bool(user.is_temp_password),
        "temp_password_expired": temp_expired,
        "temp_password_expires_at": iso_or_none(user.temp_password_expires_at),
        "password_changed_at": iso_or_none(user.password_changed_at),
        "password_expires_at": iso_or_none(password_expires_at),
        "password_expired": password_expired,
        "password_expiring_soon": password_expiring_soon,
        "days_until_expiry": days_until_expiry,
        "locked": locked,
        "locked_until": iso_or_none(user.locked_until) if locked else None,
    }


def serialize_auth_user(user: User, policy: Dict[str, int]) -> Dict[str, Any]:
    pwd_status = compute_password_status(user, policy)
    return {
        "id": user.id,
        "username": user.username,
        "display_name": user.display_name or user.username,
        "phone": user.phone,
        "email": user.email,
        "department": user.department,
        "job_title": user.job_title,
        "avatar_url": user.avatar_url,
        "is_super_admin": bool(user.is_super_admin),
        "status": user.status,
        "default_subsystem_id": user.default_subsystem_id,
        "last_login_at": iso_or_none(user.last_login_at),
        "last_login_ip": user.last_login_ip,
        "security": pwd_status,
    }


def create_captcha_challenge(db: Database, *, client_ip: str = "") -> Dict[str, Any]:
    code, image_data_uri = generate_captcha(length=4)
    now = utc_now()
    challenge = CaptchaChallenge(
        answer_hash=hash_secret(code.lower()),
        client_ip=client_ip[:64],
        created_at=now,
        expires_at=now + timedelta(seconds=conf.captcha_ttl),
    )
    with db.session() as s:
        s.add(challenge)
        s.flush()
        cid = challenge.id
    return {
        "captcha_id": cid,
        "image": image_data_uri,
        "expires_in": conf.captcha_ttl,
    }


def _commit_and_raise(session: Session, err: ServiceError) -> None:
    """Commit security state (lockout count, consumed captcha, audit log) before raising ServiceError."""
    session.commit()
    raise err


def _consume_captcha(session: Session, captcha_id: str, captcha_code: str) -> None:
    if not captcha_id or not captcha_code:
        raise ServiceError("请输入图形验证码", status=400, data={"captcha_required": True})
    now = utc_now()
    res = session.execute(
        update(CaptchaChallenge)
        .where(
            CaptchaChallenge.id == captcha_id.strip(),
            CaptchaChallenge.consumed_at.is_(None),
        )
        .values(consumed_at=now)
    )
    if res.rowcount != 1:
        raise ServiceError("验证码无效或已使用，请刷新重试", status=400, data={"captcha_required": True})
    row = session.get(CaptchaChallenge, captcha_id.strip())
    if row is None or row.expires_at < now:
        _commit_and_raise(session, ServiceError("验证码已过期，请刷新重试", status=400, data={"captcha_required": True}))
    if row.answer_hash != hash_secret(captcha_code.strip().lower()):
        _commit_and_raise(session, ServiceError("验证码错误，请重试", status=400, data={"captcha_required": True}))


def login(
    db: Database,
    payload: Dict[str, Any],
    *,
    client_ip: str = "",
    user_agent: str = "",
) -> Tuple[Dict[str, Any], Optional[str], int]:
    """
    Authenticate user for CAS SSO or admin portal.
    Returns (response_data, cookie_token_or_None, cookie_max_age).
    """
    encrypted = bool(payload.get("encrypted", conf.sm2_enabled))
    username = decrypt_sensitive_field(payload.get("username", ""), encrypted=encrypted).strip().lower()
    password = decrypt_sensitive_field(payload.get("password", ""), encrypted=encrypted)
    captcha_id = str(payload.get("captcha_id") or "").strip()
    captcha_code = str(payload.get("captcha_code") or "").strip()
    remember_me = bool(payload.get("remember_me", False))
    service_url = str(payload.get("service") or "").strip()
    renew = bool(payload.get("renew", False))

    if not username or not password:
        raise ServiceError("请输入用户名和密码", status=400)

    now = utc_now()

    with db.session() as s:
        policy = get_security_policy_in_session(s)
        captcha_threshold = policy["captcha_threshold"]
        lockout_threshold = policy["lockout_threshold"]
        lockout_minutes = policy["lockout_duration_minutes"]

        # 1. IP-based sliding window rate limit (last 15 minutes)
        if client_ip:
            ip_failures = int(
                s.execute(
                    select(func.count())
                    .select_from(LoginAttempt)
                    .where(
                        LoginAttempt.client_ip == client_ip,
                        LoginAttempt.succeeded.is_(False),
                        LoginAttempt.created_at >= now - timedelta(minutes=15),
                    )
                ).scalar_one()
                or 0
            )
            if ip_failures >= conf.ip_rate_limit_max_failures:
                record_audit_in_session(
                    s,
                    action="auth.login",
                    actor_username=username,
                    status="failure",
                    client_ip=client_ip,
                    user_agent=user_agent,
                    detail={"reason": "ip_rate_limited"},
                )
                _commit_and_raise(s, ServiceError("当前网络失败次数过多，请 15 分钟后再试", status=429))

        # 2. Validate service whitelist if CAS service is provided
        target_subsystem: Optional[Subsystem] = None
        if service_url:
            target_subsystem = find_authorized_subsystem(s, service_url)
            if target_subsystem is None:
                raise ServiceError("目标业务系统未在认证白名单中或授权已到期", status=403)

        user = s.execute(select(User).where(User.username == username)).scalar_one_or_none()

        # 3. Check lock status before password check
        if user is not None and user.locked_until is not None and user.locked_until > now:
            remain_min = max(1, int((user.locked_until - now).total_seconds() // 60) + 1)
            s.add(LoginAttempt(username=username, client_ip=client_ip, succeeded=False, reason="locked", created_at=now))
            record_audit_in_session(
                s,
                action="auth.login",
                actor_user_id=user.id,
                actor_username=user.username,
                status="failure",
                client_ip=client_ip,
                user_agent=user_agent,
                detail={"reason": "account_locked", "remaining_minutes": remain_min},
            )
            _commit_and_raise(
                s,
                ServiceError(
                    f"账号已锁定，请在约 {remain_min} 分钟后重试，或联系管理员解锁",
                    status=423,
                    data={"locked": True, "locked_until": iso_or_none(user.locked_until), "captcha_required": True},
                ),
            )

        # Auto-reset expired lock
        if user is not None and user.locked_until is not None and user.locked_until <= now:
            user.locked_until = None
            user.failed_login_count = 0

        # 4. Require captcha when failed attempts >= threshold
        failed_count = user.failed_login_count if user is not None else 0
        if failed_count >= captcha_threshold:
            _consume_captcha(s, captcha_id, captcha_code)

        # 5. Constant-time password verification (mitigates username enumeration timing)
        if user is None:
            verify_password(password, DUMMY_PASSWORD_HASH)
            s.add(LoginAttempt(username=username, client_ip=client_ip, succeeded=False, reason="bad_credentials", created_at=now))
            record_audit_in_session(
                s,
                action="auth.login",
                actor_username=username,
                status="failure",
                client_ip=client_ip,
                user_agent=user_agent,
                detail={"reason": "user_not_found"},
            )
            _commit_and_raise(s, ServiceError("用户名或密码不正确", status=401))

        if user.status != "active":
            verify_password(password, DUMMY_PASSWORD_HASH)
            s.add(LoginAttempt(username=username, client_ip=client_ip, succeeded=False, reason="disabled", created_at=now))
            record_audit_in_session(
                s,
                action="auth.login",
                actor_user_id=user.id,
                actor_username=user.username,
                status="failure",
                client_ip=client_ip,
                user_agent=user_agent,
                detail={"reason": "account_disabled"},
            )
            _commit_and_raise(s, ServiceError("该账号已被停用，请联系管理员", status=403))

        if not verify_password(password, user.password_hash):
            user.failed_login_count += 1
            s.add(LoginAttempt(username=username, client_ip=client_ip, succeeded=False, reason="bad_password", created_at=now))
            require_captcha = user.failed_login_count >= captcha_threshold

            if user.failed_login_count >= lockout_threshold:
                user.locked_until = now + timedelta(minutes=lockout_minutes)
                record_audit_in_session(
                    s,
                    action="auth.account_locked",
                    actor_user_id=user.id,
                    actor_username=user.username,
                    target_type="user",
                    target_id=user.id,
                    status="failure",
                    client_ip=client_ip,
                    user_agent=user_agent,
                    detail={"failed_count": user.failed_login_count, "lockout_minutes": lockout_minutes},
                )
                _commit_and_raise(
                    s,
                    ServiceError(
                        f"密码连续错误 {lockout_threshold} 次，账号已锁定 {lockout_minutes} 分钟",
                        status=423,
                        data={"locked": True, "locked_until": iso_or_none(user.locked_until), "captcha_required": True},
                    ),
                )

            remaining = lockout_threshold - user.failed_login_count
            record_audit_in_session(
                s,
                action="auth.login",
                actor_user_id=user.id,
                actor_username=user.username,
                status="failure",
                client_ip=client_ip,
                user_agent=user_agent,
                detail={"reason": "bad_password", "failed_count": user.failed_login_count},
            )
            _commit_and_raise(
                s,
                ServiceError(
                    f"用户名或密码不正确，剩余 {remaining} 次尝试机会",
                    status=401,
                    data={"captcha_required": require_captcha, "remaining_attempts": remaining},
                ),
            )

        # 6. Check temporary dynamic password expiry!
        pwd_status = compute_password_status(user, policy, now)
        if pwd_status["temp_password_expired"]:
            s.add(LoginAttempt(username=username, client_ip=client_ip, succeeded=False, reason="temp_pwd_expired", created_at=now))
            record_audit_in_session(
                s,
                action="auth.login",
                actor_user_id=user.id,
                actor_username=user.username,
                status="failure",
                client_ip=client_ip,
                user_agent=user_agent,
                detail={"reason": "temp_password_expired"},
            )
            _commit_and_raise(s, ServiceError("动态临时密码已过有效期，请联系管理员重新重置密码", status=403))

        # Credentials valid -> clear failure counter
        user.failed_login_count = 0
        user.locked_until = None
        s.add(LoginAttempt(username=username, client_ip=client_ip, succeeded=True, reason="ok", created_at=now))

        # 7. Check whether user MUST change password (first login / dynamic temp password / password expired)
        cas_policy = get_cas_policy_in_session(s)
        if pwd_status["must_change_password"]:
            change_token = generate_token("CHG-", 32)
            ttl = cas_policy["password_change_token_ttl"]
            s.add(
                CasSession(
                    token_hash=hash_secret(change_token),
                    user_id=user.id,
                    token_type="password_change",
                    remember_me=False,
                    client_ip=client_ip[:64],
                    user_agent=user_agent[:512],
                    created_at=now,
                    last_seen_at=now,
                    expires_at=now + timedelta(seconds=ttl),
                )
            )
            record_audit_in_session(
                s,
                action="auth.login_require_password_change",
                actor_user_id=user.id,
                actor_username=user.username,
                status="success",
                client_ip=client_ip,
                user_agent=user_agent,
                detail={"reason": pwd_status["must_change_reason"]},
            )
            return (
                {
                    "requires_password_change": True,
                    "reason": pwd_status["must_change_reason"],
                    "password_change_token": change_token,
                    "expires_in": ttl,
                    "user": serialize_auth_user(user, policy),
                    "service": service_url,
                },
                None,
                0,
            )

        # 8. Issue full SSO session (TGC)
        user.last_login_at = now
        user.last_login_ip = client_ip[:64]
        ttl = cas_policy["sso_remember_ttl"] if remember_me else cas_policy["sso_session_ttl"]
        tgc_token = generate_token("TGC-", 32)
        cas_sess = CasSession(
            token_hash=hash_secret(tgc_token),
            user_id=user.id,
            token_type="sso",
            remember_me=remember_me,
            client_ip=client_ip[:64],
            user_agent=user_agent[:512],
            created_at=now,
            last_seen_at=now,
            expires_at=now + timedelta(seconds=ttl),
        )
        s.add(cas_sess)
        s.flush()

        redirect_url = ""
        if target_subsystem is not None and service_url:
            ticket = issue_service_ticket_in_session(
                s,
                cas_session=cas_sess,
                user=user,
                subsystem=target_subsystem,
                service_url=service_url,
                renew=renew,
                client_ip=client_ip,
                user_agent=user_agent,
            )
            redirect_url = append_query_params(service_url, {"ticket": ticket})
        elif not service_url and user.default_subsystem_id:
            default_sub = s.get(Subsystem, user.default_subsystem_id)
            if (
                default_sub is not None
                and default_sub.status == "active"
                and (default_sub.expires_at is None or default_sub.expires_at >= now)
            ):
                target_url = default_sub.cas_callback_url
                if default_sub.cas_login_url:
                    target_url = append_query_params(target_url, {"redirect_url": default_sub.cas_login_url})
                ticket = issue_service_ticket_in_session(
                    s,
                    cas_session=cas_sess,
                    user=user,
                    subsystem=default_sub,
                    service_url=target_url,
                    renew=False,
                    client_ip=client_ip,
                    user_agent=user_agent,
                )
                redirect_url = append_query_params(target_url, {"ticket": ticket})

        record_audit_in_session(
            s,
            action="auth.login",
            actor_user_id=user.id,
            actor_username=user.username,
            status="success",
            client_ip=client_ip,
            user_agent=user_agent,
            detail={"remember_me": remember_me, "has_service": bool(service_url)},
        )

        return (
            {
                "requires_password_change": False,
                "token": tgc_token,
                "expires_in": ttl,
                "redirect_url": redirect_url,
                "user": serialize_auth_user(user, policy),
            },
            tgc_token,
            ttl,
        )


def resolve_session(
    db: Database,
    raw_token: str,
    *,
    allow_password_change_only: bool = False,
) -> Optional[Tuple[CasSession, User, Dict[str, int]]]:
    """Validate raw TGC / Bearer token and return (CasSession, User, security_policy)."""
    if not raw_token:
        return None
    token_hash = hash_secret(raw_token.strip())
    now = utc_now()
    with db.session() as s:
        sess = s.execute(
            select(CasSession).where(
                CasSession.token_hash == token_hash,
                CasSession.revoked_at.is_(None),
                CasSession.expires_at > now,
            )
        ).scalar_one_or_none()
        if sess is None:
            return None
        if sess.token_type == "password_change" and not allow_password_change_only:
            return None
        user = s.get(User, sess.user_id)
        if user is None or user.status != "active":
            return None
        policy = get_security_policy_in_session(s)
        if sess.token_type == "sso":
            pwd_status = compute_password_status(user, policy, now)
            if pwd_status["must_change_password"] and not allow_password_change_only:
                return None
        sess.last_seen_at = now
        s.flush()
        s.expunge(sess)
        s.expunge(user)
        return sess, user, policy


def change_password(
    db: Database,
    *,
    raw_token: str,
    payload: Dict[str, Any],
    client_ip: str = "",
    user_agent: str = "",
) -> Dict[str, Any]:
    """
    Change current user's password (works for both active SSO sessions and restricted
    `password_change` sessions). Enforces complexity, history reuse prevention, and
    revokes all existing sessions after update.
    """
    resolved = resolve_session(db, raw_token, allow_password_change_only=True)
    if resolved is None:
        raise ServiceError("会话无效或已过期，请重新登录", status=401)
    _sess, token_user, _ = resolved

    encrypted = bool(payload.get("encrypted", conf.sm2_enabled))
    current_password = decrypt_sensitive_field(payload.get("current_password", ""), encrypted=encrypted)
    new_password = decrypt_sensitive_field(payload.get("new_password", ""), encrypted=encrypted)

    now = utc_now()
    with db.session() as s:
        user = s.get(User, token_user.id)
        if user is None or user.status != "active":
            raise ServiceError("用户不可用", status=403)
        policy = get_security_policy_in_session(s)

        if not verify_password(current_password, user.password_hash):
            record_audit_in_session(
                s,
                action="auth.change_password",
                actor_user_id=user.id,
                actor_username=user.username,
                status="failure",
                client_ip=client_ip,
                user_agent=user_agent,
                detail={"reason": "wrong_current_password"},
            )
            _commit_and_raise(s, ServiceError("当前密码不正确", status=400))

        valid, err_msg = validate_password_complexity(
            new_password,
            min_length=policy["password_min_length"],
            max_length=policy["password_max_length"],
            username=user.username,
        )
        if not valid:
            raise ServiceError(err_msg, status=400)

        if current_password == new_password:
            raise ServiceError("新密码不能与当前密码相同", status=400)

        history_limit = int(policy["password_history_count"])
        if history_limit > 0:
            recent = (
                s.execute(
                    select(PasswordHistory.password_hash)
                    .where(PasswordHistory.user_id == user.id)
                    .order_by(PasswordHistory.id.desc())
                    .limit(history_limit)
                )
                .scalars()
                .all()
            )
            if is_password_reused(new_password, recent):
                raise ServiceError(f"新密码不能与最近 {history_limit} 次使用过的密码重复", status=400)

        new_hash = hash_password(new_password)
        user.password_hash = new_hash
        user.must_change_password = False
        user.is_temp_password = False
        user.temp_password_expires_at = None
        user.password_changed_at = now
        user.updated_at = now

        s.add(PasswordHistory(user_id=user.id, password_hash=new_hash, created_at=now))

        # Trim old history entries beyond reasonable cap
        keep_count = max(history_limit, 10)
        old_ids = (
            s.execute(
                select(PasswordHistory.id)
                .where(PasswordHistory.user_id == user.id)
                .order_by(PasswordHistory.id.desc())
                .offset(keep_count)
            )
            .scalars()
            .all()
        )
        if old_ids:
            for old_id in old_ids:
                row = s.get(PasswordHistory, old_id)
                if row is not None:
                    s.delete(row)

        # Revoke all existing sessions for this user (credential rotation security)
        s.execute(
            update(CasSession)
            .where(CasSession.user_id == user.id, CasSession.revoked_at.is_(None))
            .values(revoked_at=now)
        )

        record_audit_in_session(
            s,
            action="auth.change_password",
            actor_user_id=user.id,
            actor_username=user.username,
            target_type="user",
            target_id=user.id,
            status="success",
            client_ip=client_ip,
            user_agent=user_agent,
        )

    return {"changed": True, "reauthenticate": True}


def logout_session(
    db: Database,
    raw_token: str,
    *,
    client_ip: str = "",
    user_agent: str = "",
) -> Dict[str, Any]:
    """Revoke SSO session and dispatch back-channel CAS 3.0 Single Logout notifications."""
    if not raw_token:
        return {"ok": True, "slo": {"sent": 0, "failed": 0}}
    token_hash = hash_secret(raw_token.strip())
    now = utc_now()
    slo_targets: List[Tuple[str, str]] = []
    with db.session() as s:
        sess = s.execute(select(CasSession).where(CasSession.token_hash == token_hash)).scalar_one_or_none()
        if sess is None:
            return {"ok": True, "slo": {"sent": 0, "failed": 0}}
        if sess.revoked_at is None:
            sess.revoked_at = now
        user = s.get(User, sess.user_id)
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
            action="auth.logout",
            actor_user_id=sess.user_id,
            actor_username=user.username if user else "",
            target_type="session",
            target_id=sess.id,
            status="success",
            client_ip=client_ip,
            user_agent=user_agent,
            detail={"slo_targets": len(slo_targets)},
        )

    slo_result = dispatch_slo_notifications(slo_targets) if slo_targets else {"sent": 0, "failed": 0}
    return {"ok": True, "slo": slo_result}


def update_default_subsystem(
    db: Database,
    *,
    user_id: str,
    subsystem_id: Optional[str],
) -> Dict[str, Any]:
    with db.session() as s:
        user = s.get(User, user_id)
        if user is None:
            raise ServiceError("用户不存在", status=404)
        if subsystem_id:
            sub = s.get(Subsystem, subsystem_id.strip())
            if sub is None or sub.status != "active":
                raise ServiceError("所选子系统不存在或已停用", status=400)
            user.default_subsystem_id = sub.id
        else:
            user.default_subsystem_id = None
        user.updated_at = utc_now()
    return {"default_subsystem_id": subsystem_id or None}


def update_own_profile(
    db: Database,
    *,
    user_id: str,
    payload: Dict[str, Any],
    client_ip: str = "",
    user_agent: str = "",
) -> Dict[str, Any]:
    """Allow an authenticated user to update their own non-privileged profile attributes."""
    if not isinstance(payload, dict):
        raise ServiceError("请求参数必须为对象", status=400)

    limits = {
        "display_name": (64, "姓名/显示名称"),
        "phone": (32, "手机号"),
        "email": (128, "电子邮箱"),
        "department": (128, "所属部门"),
        "job_title": (64, "职务"),
    }

    updates: Dict[str, str] = {}
    for field, (max_len, label) in limits.items():
        if field not in payload:
            continue
        raw = payload.get(field)
        if raw is None:
            val = ""
        elif isinstance(raw, str):
            val = raw.strip()
        else:
            raise ServiceError(f"{label}必须为字符串", status=400)
        if len(val) > max_len:
            raise ServiceError(f"{label}长度不能超过 {max_len} 个字符", status=400)
        if field == "email" and val and ("@" not in val or "." not in val.split("@")[-1]):
            raise ServiceError("请输入有效的电子邮箱地址", status=400)
        updates[field] = val

    with db.session() as s:
        user = s.get(User, user_id)
        if user is None:
            raise ServiceError("用户不存在", status=404)
        policy = get_security_policy_in_session(s)
        changed_fields: List[str] = []
        for field, val in updates.items():
            if field == "display_name" and not val:
                val = user.username
            if getattr(user, field) != val:
                setattr(user, field, val)
                changed_fields.append(field)
        if changed_fields:
            user.updated_at = utc_now()
            record_audit_in_session(
                s,
                action="auth.profile_update",
                actor_user_id=user.id,
                actor_username=user.username,
                target_type="user",
                target_id=user.id,
                status="success",
                client_ip=client_ip,
                user_agent=user_agent,
                detail={"fields": changed_fields},
            )
        return serialize_auth_user(user, policy)

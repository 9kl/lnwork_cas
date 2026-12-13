# -*- coding: utf-8 -*-
"""Standard CAS 3.0 protocol engine: whitelist matching, tickets, XML/JSON responses, SLO, cleanup."""

from __future__ import annotations

import json
import logging
import secrets
import uuid
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse
from xml.sax.saxutils import escape as xml_escape

import urllib3
from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from lnwork_cas.config import conf
from lnwork_cas.db.base import iso_or_none, utc_now
from lnwork_cas.db.database import Database
from lnwork_cas.db.models import (
    CaptchaChallenge,
    CasSession,
    CasSessionService,
    LoginAttempt,
    ServiceTicket,
    Subsystem,
    User,
)
from lnwork_cas.security.password import verify_secret
from lnwork_cas.services.audit_service import record_audit_in_session
from lnwork_cas.services.config_service import get_cas_policy_in_session, get_security_policy_in_session

logger = logging.getLogger("lnwork_cas")

_http_pool = urllib3.PoolManager(num_pools=8, maxsize=8, retries=False)


def normalize_service_url(raw_url: str) -> str:
    """Validate and normalize an HTTP(S) CAS service URL; returns '' if invalid."""
    text = (raw_url or "").strip()
    if not text or len(text) > 1024:
        return ""
    parsed = urlparse(text)
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
        return ""
    scheme = parsed.scheme.lower()
    host = (parsed.hostname or "").lower()
    if not host:
        return ""
    try:
        port = parsed.port
    except ValueError:
        return ""
    if (scheme == "http" and port == 80) or (scheme == "https" and port == 443):
        port = None
    netloc = f"{host}:{port}" if port else host
    path = parsed.path or "/"
    return urlunparse((scheme, netloc, path, "", parsed.query, ""))


def _service_base(url: str) -> Tuple[str, str, str]:
    parsed = urlparse(url)
    path = (parsed.path or "/").rstrip("/") or "/"
    return parsed.scheme.lower(), parsed.netloc.lower(), path


def service_matches_registered(service_url: str, registered_callback_url: str) -> bool:
    """Match a requested CAS service URL against a registered subsystem callback URL."""
    norm_service = normalize_service_url(service_url)
    norm_registered = normalize_service_url(registered_callback_url)
    if not norm_service or not norm_registered:
        return False
    s_scheme, s_netloc, s_path = _service_base(norm_service)
    r_scheme, r_netloc, r_path = _service_base(norm_registered)
    if s_scheme != r_scheme or s_netloc != r_netloc:
        return False
    if r_path == "/":
        return True
    return s_path == r_path or s_path.startswith(r_path + "/")


def find_authorized_subsystem(session: Session, service_url: str) -> Optional[Subsystem]:
    """Return active, non-expired registered Subsystem matching service_url, or None."""
    norm = normalize_service_url(service_url)
    if not norm:
        return None
    now = utc_now()
    subsystems = (
        session.execute(
            select(Subsystem)
            .where(Subsystem.status == "active")
            .order_by(Subsystem.sort_order.asc())
        )
        .scalars()
        .all()
    )
    for sub in subsystems:
        if sub.expires_at is not None and sub.expires_at < now:
            continue
        if service_matches_registered(norm, sub.cas_callback_url):
            return sub
    return None


def append_query_params(url: str, params: Dict[str, str]) -> str:
    parsed = urlparse(url)
    existing = parse_qsl(parsed.query, keep_blank_values=True)
    filtered = [(k, v) for k, v in existing if k not in params]
    for k, v in params.items():
        filtered.append((k, v))
    new_query = urlencode(filtered)
    return urlunparse(
        (parsed.scheme, parsed.netloc, parsed.path, parsed.params, new_query, parsed.fragment)
    )


def issue_service_ticket_in_session(
    session: Session,
    *,
    cas_session: CasSession,
    user: User,
    subsystem: Subsystem,
    service_url: str,
    renew: bool = False,
    client_ip: str = "",
    user_agent: str = "",
) -> str:
    norm_service = normalize_service_url(service_url)
    if not norm_service:
        raise ValueError("无效的服务回调地址")
    now = utc_now()
    cas_policy = get_cas_policy_in_session(session)
    ticket = f"ST-{secrets.token_urlsafe(32)}"
    st = ServiceTicket(
        ticket=ticket,
        session_id=cas_session.id,
        user_id=user.id,
        subsystem_id=subsystem.id,
        service_url=norm_service,
        renew=bool(renew),
        created_at=now,
        expires_at=now + timedelta(seconds=cas_policy["service_ticket_ttl"]),
    )
    session.add(st)

    # Record for CAS 3.0 Single Logout (SLO)
    session.add(
        CasSessionService(
            session_id=cas_session.id,
            subsystem_id=subsystem.id,
            ticket=ticket,
            service_url=norm_service,
            slo_url=subsystem.slo_url if subsystem.slo_enabled and subsystem.slo_url else "",
            created_at=now,
        )
    )
    record_audit_in_session(
        session,
        action="cas.ticket_issue",
        actor_user_id=user.id,
        actor_username=user.username,
        target_type="subsystem",
        target_id=subsystem.app_code,
        status="success",
        client_ip=client_ip,
        user_agent=user_agent,
        detail={"service": norm_service, "renew": bool(renew)},
    )
    return ticket


def validate_service_ticket(
    db: Database,
    *,
    ticket: str,
    service: str,
    protocol: str = "p3",
    fmt: str = "XML",
    client_ip: str = "",
    user_agent: str = "",
) -> Tuple[bytes, str, int]:
    """
    Atomically validate & consume a CAS Service Ticket.
    Supports CAS 1.0 (/cas/validate), CAS 2.0 (/cas/serviceValidate), CAS 3.0 (/cas/p3/serviceValidate),
    and both XML (default) and JSON (`format=JSON`) per Apereo CAS 3.0 specification.
    Returns (body_bytes, content_type, http_status).
    """
    fmt_upper = (fmt or "XML").strip().upper()
    if fmt_upper not in {"XML", "JSON"}:
        fmt_upper = "XML"

    ticket_str = (ticket or "").strip()
    service_str = (service or "").strip()

    if not ticket_str or not service_str:
        return _format_validation_failure(
            protocol, fmt_upper, "INVALID_REQUEST", "Both 'ticket' and 'service' parameters are required."
        )

    if not ticket_str.startswith("ST-"):
        return _format_validation_failure(
            protocol, fmt_upper, "INVALID_TICKET_SPEC", "Ticket format is invalid."
        )

    norm_service = normalize_service_url(service_str)
    if not norm_service:
        return _format_validation_failure(
            protocol, fmt_upper, "INVALID_SERVICE", "Service URL is malformed."
        )

    now = utc_now()
    with db.session() as s:
        # Atomic single-use consumption: only one concurrent caller can mark consumed_at
        res = s.execute(
            update(ServiceTicket)
            .where(
                ServiceTicket.ticket == ticket_str,
                ServiceTicket.consumed_at.is_(None),
            )
            .values(consumed_at=now)
        )
        if res.rowcount != 1:
            record_audit_in_session(
                s,
                action="cas.ticket_validate",
                status="failure",
                client_ip=client_ip,
                user_agent=user_agent,
                detail={"reason": "INVALID_TICKET", "service": norm_service},
            )
            return _format_validation_failure(
                protocol, fmt_upper, "INVALID_TICKET", f"Ticket '{ticket_str}' not recognized or already consumed."
            )

        st = s.get(ServiceTicket, ticket_str)
        if st is None or st.expires_at < now:
            record_audit_in_session(
                s,
                action="cas.ticket_validate",
                status="failure",
                client_ip=client_ip,
                user_agent=user_agent,
                detail={"reason": "TICKET_EXPIRED", "service": norm_service},
            )
            return _format_validation_failure(
                protocol, fmt_upper, "INVALID_TICKET", "Ticket has expired."
            )

        if st.service_url != norm_service:
            record_audit_in_session(
                s,
                action="cas.ticket_validate",
                actor_user_id=st.user_id,
                status="failure",
                client_ip=client_ip,
                user_agent=user_agent,
                detail={"reason": "INVALID_SERVICE", "expected": st.service_url, "actual": norm_service},
            )
            return _format_validation_failure(
                protocol,
                fmt_upper,
                "INVALID_SERVICE",
                "Ticket does not match supplied service.",
            )

        user = s.get(User, st.user_id)
        if user is None or user.status != "active":
            return _format_validation_failure(
                protocol, fmt_upper, "INVALID_TICKET", "User account is unavailable."
            )

        policy = get_security_policy_in_session(s)
        pwd_expires_at = None
        if not user.password_never_expires and policy["password_max_age_days"] > 0:
            pwd_expires_at = iso_or_none(
                user.password_changed_at + timedelta(days=policy["password_max_age_days"])
            )

        attributes: Dict[str, Any] = {
            "userId": user.id,
            "username": user.username,
            "displayName": user.display_name or user.username,
            "phone": user.phone,
            "email": user.email,
            "department": user.department,
            "jobTitle": user.job_title,
            "isSuperAdmin": "true" if user.is_super_admin else "false",
            "authenticationDate": iso_or_none(st.created_at) or "",
            "isFromNewLogin": "true" if st.renew else "false",
        }
        if pwd_expires_at:
            attributes["passwordExpiresAt"] = pwd_expires_at

        record_audit_in_session(
            s,
            action="cas.ticket_validate",
            actor_user_id=user.id,
            actor_username=user.username,
            target_type="service",
            target_id=norm_service[:64],
            status="success",
            client_ip=client_ip,
            user_agent=user_agent,
            detail={"protocol": protocol, "format": fmt_upper},
        )
        return _format_validation_success(protocol, fmt_upper, user.username, attributes)


def _format_validation_success(
    protocol: str,
    fmt: str,
    username: str,
    attributes: Dict[str, Any],
) -> Tuple[bytes, str, int]:
    if protocol == "v1":
        return f"yes\n{username}\n".encode("utf-8"), "text/plain; charset=utf-8", 200

    include_attrs = protocol == "p3"
    if fmt == "JSON":
        auth_success: Dict[str, Any] = {"user": username}
        if include_attrs:
            auth_success["attributes"] = {k: [v] for k, v in attributes.items() if v != ""}
        body = json.dumps({"serviceResponse": {"authenticationSuccess": auth_success}}, ensure_ascii=False)
        return body.encode("utf-8"), "application/json; charset=utf-8", 200

    # CAS 2.0 / 3.0 standard XML
    attr_xml = ""
    if include_attrs:
        lines = []
        for k, v in attributes.items():
            if v == "":
                continue
            lines.append(f"      <cas:{k}>{xml_escape(str(v))}</cas:{k}>")
        if lines:
            attr_xml = "\n    <cas:attributes>\n" + "\n".join(lines) + "\n    </cas:attributes>"
    xml = (
        '<cas:serviceResponse xmlns:cas="http://www.yale.edu/tp/cas">\n'
        "  <cas:authenticationSuccess>\n"
        f"    <cas:user>{xml_escape(username)}</cas:user>{attr_xml}\n"
        "  </cas:authenticationSuccess>\n"
        "</cas:serviceResponse>\n"
    )
    return xml.encode("utf-8"), "application/xml; charset=utf-8", 200


def _format_validation_failure(
    protocol: str,
    fmt: str,
    code: str,
    description: str,
) -> Tuple[bytes, str, int]:
    if protocol == "v1":
        return b"no\n\n", "text/plain; charset=utf-8", 200

    if fmt == "JSON":
        body = json.dumps(
            {"serviceResponse": {"authenticationFailure": {"code": code, "description": description}}},
            ensure_ascii=False,
        )
        return body.encode("utf-8"), "application/json; charset=utf-8", 200

    xml = (
        '<cas:serviceResponse xmlns:cas="http://www.yale.edu/tp/cas">\n'
        f'  <cas:authenticationFailure code="{xml_escape(code)}">{xml_escape(description)}</cas:authenticationFailure>\n'
        "</cas:serviceResponse>\n"
    )
    return xml.encode("utf-8"), "application/xml; charset=utf-8", 200


def build_slo_logout_request(ticket: str) -> str:
    req_id = f"LR-{uuid.uuid4().hex}"
    issue_instant = utc_now().strftime("%Y-%m-%dT%H:%M:%SZ")
    return (
        '<samlp:LogoutRequest xmlns:samlp="urn:oasis:names:tc:SAML:2.0:protocol" '
        f'ID="{req_id}" Version="2.0" IssueInstant="{issue_instant}">'
        '<saml:NameID xmlns:saml="urn:oasis:names:tc:SAML:2.0:assertion">@NOT_USED@</saml:NameID>'
        f"<samlp:SessionIndex>{xml_escape(ticket)}</samlp:SessionIndex>"
        "</samlp:LogoutRequest>"
    )


def dispatch_slo_notifications(targets: List[Tuple[str, str]]) -> Dict[str, int]:
    """Send CAS 3.0 back-channel Single Logout POST notifications to registered SLO endpoints."""
    sent = 0
    failed = 0
    for slo_url, ticket in targets:
        if not slo_url or not normalize_service_url(slo_url):
            continue
        payload = urlencode({"logoutRequest": build_slo_logout_request(ticket)})
        try:
            resp = _http_pool.request(
                "POST",
                slo_url,
                body=payload.encode("utf-8"),
                headers={"Content-Type": "application/x-www-form-urlencoded"},
                timeout=urllib3.Timeout(connect=conf.slo_timeout, read=conf.slo_timeout),
                redirect=False,
            )
            if 200 <= resp.status < 300:
                sent += 1
            else:
                failed += 1
                logger.warning("SLO notification to %s returned HTTP %s", slo_url, resp.status)
        except Exception as exc:
            failed += 1
            logger.warning("SLO notification to %s failed: %s", slo_url, exc)
    return {"sent": sent, "failed": failed}


def check_subsystem_authorized(
    db: Database,
    *,
    app_id: str,
    app_secret: str,
) -> Tuple[Dict[str, Any], int]:
    """Check whether a subsystem's credentials and authorization status are valid."""
    app_id = (app_id or "").strip()
    app_secret = (app_secret or "").strip()
    if not app_id or not app_secret:
        return {"status": "error", "authorized": -1, "expiration_ts": 0, "message": "缺少 app_id 或 app_secret"}, 400

    with db.read_session() as s:
        sub = s.execute(
            select(Subsystem).where((Subsystem.app_code == app_id) | (Subsystem.id == app_id))
        ).scalar_one_or_none()
        if sub is None or not verify_secret(app_secret, sub.app_secret_hash):
            return {
                "status": "error",
                "authorized": -1,
                "expiration_ts": 0,
                "message": "app_id 或 app_secret 不正确",
            }, 403

        now = utc_now()
        exp_ts = int(sub.expires_at.timestamp()) if sub.expires_at is not None else 0
        if sub.status != "active":
            return {
                "status": "success",
                "authorized": -1,
                "expiration_ts": exp_ts,
                "message": "服务已禁用",
            }, 200
        if sub.expires_at is not None and now > sub.expires_at:
            return {
                "status": "success",
                "authorized": 0,
                "expiration_ts": exp_ts,
                "message": "服务已到期",
            }, 200
        return {
            "status": "success",
            "authorized": 1,
            "expiration_ts": exp_ts,
            "message": "服务正常",
        }, 200


def cleanup_expired_records(db: Database) -> Dict[str, int]:
    """Background sweeper: delete expired tickets, captchas, old revoked/expired sessions & attempts."""
    now = utc_now()
    stale_cutoff = now - timedelta(days=7)
    attempt_cutoff = now - timedelta(days=30)
    with db.session() as s:
        r_tickets = s.execute(
            delete(ServiceTicket).where(
                (ServiceTicket.expires_at < now) | (ServiceTicket.consumed_at < now - timedelta(hours=1))
            )
        ).rowcount
        r_captchas = s.execute(
            delete(CaptchaChallenge).where(
                (CaptchaChallenge.expires_at < now) | (CaptchaChallenge.consumed_at.is_not(None))
            )
        ).rowcount
        r_sessions = s.execute(
            delete(CasSession).where(
                (CasSession.expires_at < stale_cutoff)
                | (CasSession.revoked_at < stale_cutoff)
            )
        ).rowcount
        r_attempts = s.execute(
            delete(LoginAttempt).where(LoginAttempt.created_at < attempt_cutoff)
        ).rowcount
    return {
        "tickets_cleaned": int(r_tickets or 0),
        "captchas_cleaned": int(r_captchas or 0),
        "sessions_cleaned": int(r_sessions or 0),
        "attempts_cleaned": int(r_attempts or 0),
    }

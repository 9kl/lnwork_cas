# -*- coding: utf-8 -*-
"""Standard CAS 3.0 protocol endpoints mounted under /cas/*."""

from __future__ import annotations

import json
from urllib.parse import urlencode

from lnwork_cas.db import get_database
from lnwork_cas.db.base import utc_now
from lnwork_cas.db.models import CasSession, Subsystem, User
from lnwork_cas.security.rate_limit import rate_limiter
from lnwork_cas.services import audit_service, auth_service, cas_service, config_service
from lnwork_cas.web.helpers import (
    CAS_TGC_COOKIE,
    RequestContext,
    ResponseSpec,
    make_clear_tgc_cookie,
    redirect_response,
)
from lnwork_cas.web.request_dispatch import AsyncResource


class CasProtocolResource(AsyncResource):
    """
    Standard CAS 3.0 protocol resource:
      - GET  /cas/login              (service, renew, gateway)
      - GET  /cas/logout             (service)
      - GET  /cas/validate           (CAS 1.0 plain text)
      - GET  /cas/serviceValidate    (CAS 2.0 XML/JSON)
      - GET  /cas/p3/serviceValidate (CAS 3.0 XML/JSON with user attributes)
      - POST /cas/authorized         (Subsystem app_id + app_secret authorization query)
    """

    def _handle(self, ctx: RequestContext) -> ResponseSpec:
        db = get_database()
        path = ctx.path.rstrip("/")

        if ctx.method == "GET" and path == "/cas/login":
            return self._cas_login(ctx, db)

        if ctx.method == "GET" and path == "/cas/logout":
            return self._cas_logout(ctx, db)

        if ctx.method == "GET" and path == "/cas/validate":
            body, ctype, status = cas_service.validate_service_ticket(
                db,
                ticket=ctx.query("ticket"),
                service=ctx.query("service"),
                protocol="v1",
                fmt="TEXT",
                client_ip=ctx.client_ip,
                user_agent=ctx.user_agent,
            )
            return ResponseSpec(body=body, status=status, content_type=ctype)

        if ctx.method == "GET" and path == "/cas/serviceValidate":
            body, ctype, status = cas_service.validate_service_ticket(
                db,
                ticket=ctx.query("ticket"),
                service=ctx.query("service"),
                protocol="v2",
                fmt=ctx.query("format", "XML"),
                client_ip=ctx.client_ip,
                user_agent=ctx.user_agent,
            )
            return ResponseSpec(body=body, status=status, content_type=ctype)

        if ctx.method == "GET" and path == "/cas/p3/serviceValidate":
            body, ctype, status = cas_service.validate_service_ticket(
                db,
                ticket=ctx.query("ticket"),
                service=ctx.query("service"),
                protocol="p3",
                fmt=ctx.query("format", "XML"),
                client_ip=ctx.client_ip,
                user_agent=ctx.user_agent,
            )
            return ResponseSpec(body=body, status=status, content_type=ctype)

        if ctx.method == "POST" and path == "/cas/authorized":
            policy = config_service.get_security_policy(db)
            limit = int(policy.get("rate_limit_authorized_per_minute", 60))
            decision = rate_limiter.check("authorized", ctx.client_ip, limit=limit, window_seconds=60)
            hdrs = decision.headers()
            if not decision.allowed:
                audit_service.record_audit(
                    db,
                    action="security.rate_limited",
                    target_type="endpoint",
                    target_id="/cas/authorized",
                    status="failure",
                    client_ip=ctx.client_ip,
                    user_agent=ctx.user_agent,
                    detail={"scope": "authorized", "limit_per_minute": limit, "retry_after": decision.retry_after},
                )
                return ResponseSpec(
                    body=json.dumps(
                        {
                            "status": "error",
                            "authorized": -1,
                            "expiration_ts": 0,
                            "message": f"请求过于频繁，请在 {decision.retry_after} 秒后再试",
                            "retry_after": decision.retry_after,
                        },
                        ensure_ascii=False,
                    ).encode("utf-8"),
                    status=429,
                    content_type="application/json; charset=utf-8",
                    headers=hdrs,
                )
            payload = ctx.read_json()
            result, status = cas_service.check_subsystem_authorized(
                db,
                app_id=str(payload.get("app_id") or payload.get("app_code") or ""),
                app_secret=str(payload.get("app_secret") or ""),
            )
            return ResponseSpec(
                body=json.dumps(result, ensure_ascii=False).encode("utf-8"),
                status=status,
                content_type="application/json; charset=utf-8",
                headers=hdrs,
            )

        return ResponseSpec(
            body=json.dumps({"error": "CAS endpoint not found"}, ensure_ascii=False).encode("utf-8"),
            status=404,
            content_type="application/json; charset=utf-8",
        )

    def _cas_login(self, ctx: RequestContext, db) -> ResponseSpec:
        service = ctx.query("service").strip()
        renew = ctx.query("renew").strip().lower() in {"true", "1", "yes"}
        gateway = ctx.query("gateway").strip().lower() in {"true", "1", "yes"}

        if service:
            with db.read_session() as s:
                sub = cas_service.find_authorized_subsystem(s, service)
            if sub is None:
                params = urlencode({"error": "service_unauthorized", "service": service})
                return redirect_response(f"/ui/#/login?{params}")

        raw_tgc = ctx.cookie(CAS_TGC_COOKIE)
        resolved = auth_service.resolve_session(db, raw_tgc) if (raw_tgc and not renew) else None

        if resolved is not None:
            cas_sess, user, _policy = resolved
            if service:
                with db.session() as s:
                    db_sess = s.get(CasSession, cas_sess.id)
                    db_user = s.get(User, user.id)
                    sub = cas_service.find_authorized_subsystem(s, service)
                    if db_sess is not None and db_user is not None and sub is not None:
                        ticket = cas_service.issue_service_ticket_in_session(
                            s,
                            cas_session=db_sess,
                            user=db_user,
                            subsystem=sub,
                            service_url=service,
                            renew=False,
                            client_ip=ctx.client_ip,
                            user_agent=ctx.user_agent,
                        )
                        target = cas_service.append_query_params(service, {"ticket": ticket})
                        return redirect_response(target)
            # Logged in without explicit service -> default subsystem or portal
            if user.default_subsystem_id:
                now = utc_now()
                with db.session() as s:
                    db_sess = s.get(CasSession, cas_sess.id)
                    db_user = s.get(User, user.id)
                    default_sub = s.get(Subsystem, user.default_subsystem_id)
                    if (
                        db_sess is not None
                        and db_user is not None
                        and default_sub is not None
                        and default_sub.status == "active"
                        and (default_sub.expires_at is None or default_sub.expires_at >= now)
                    ):
                        target_url = default_sub.cas_callback_url
                        if default_sub.cas_login_url:
                            target_url = cas_service.append_query_params(
                                target_url, {"redirect_url": default_sub.cas_login_url}
                            )
                        ticket = cas_service.issue_service_ticket_in_session(
                            s,
                            cas_session=db_sess,
                            user=db_user,
                            subsystem=default_sub,
                            service_url=target_url,
                            renew=False,
                            client_ip=ctx.client_ip,
                            user_agent=ctx.user_agent,
                        )
                        return redirect_response(cas_service.append_query_params(target_url, {"ticket": ticket}))
            return redirect_response("/ui/#/portal")

        # Per CAS 3.0 spec: gateway=true without active SSO session redirects back without ticket
        if gateway and service and not renew:
            return redirect_response(service)

        query_params = {}
        if service:
            query_params["service"] = service
        if renew:
            query_params["renew"] = "true"
        suffix = f"?{urlencode(query_params)}" if query_params else ""
        return redirect_response(f"/ui/#/login{suffix}")

    def _cas_logout(self, ctx: RequestContext, db) -> ResponseSpec:
        raw_tgc = ctx.session_token()
        if raw_tgc:
            auth_service.logout_session(
                db,
                raw_tgc,
                client_ip=ctx.client_ip,
                user_agent=ctx.user_agent,
            )
        clear_cookie = make_clear_tgc_cookie()
        service = ctx.query("service").strip()
        if service:
            with db.read_session() as s:
                sub = cas_service.find_authorized_subsystem(s, service)
            if sub is not None:
                return redirect_response(service, cookies=[clear_cookie])
        return redirect_response("/ui/#/login?logged_out=1", cookies=[clear_cookie])

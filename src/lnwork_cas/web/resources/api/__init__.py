# -*- coding: utf-8 -*-
"""REST API dispatcher mounted under /api/*."""

from __future__ import annotations

from typing import Tuple

from lnwork_cas.db import get_database
from lnwork_cas.db.models import CasSession, User
from lnwork_cas.responses import error_response, success_response
from lnwork_cas.security.rate_limit import rate_limiter
from lnwork_cas.services import (
    asset_service,
    audit_service,
    auth_service,
    config_service,
    subsystem_service,
    user_service,
)
from lnwork_cas.web.helpers import (
    RequestContext,
    ResponseSpec,
    json_response,
    make_clear_tgc_cookie,
    make_tgc_cookie,
)
from lnwork_cas.web.request_dispatch import AsyncResource


class ApiResource(AsyncResource):
    def _handle(self, ctx: RequestContext) -> ResponseSpec:
        db = get_database()
        method = ctx.method
        path = ctx.path.rstrip("/")

        # ---- Public endpoints (no auth required) ----
        if method == "GET" and path == "/api/public/config":
            return json_response(success_response(config_service.get_public_config(db)))

        if method == "GET" and path == "/api/public/captcha":
            rl_headers, denied = self._check_rate_limit(db, ctx, "captcha", "rate_limit_captcha_per_minute")
            if denied is not None:
                return denied
            return json_response(
                success_response(auth_service.create_captcha_challenge(db, client_ip=ctx.client_ip)),
                headers=rl_headers,
            )

        if method == "GET" and path == "/api/health":
            return json_response(success_response({"status": "ok"}))

        # ---- Authentication endpoints ----
        if method == "POST" and path == "/api/auth/login":
            rl_headers, denied = self._check_rate_limit(db, ctx, "login", "rate_limit_login_per_minute")
            if denied is not None:
                return denied
            payload = ctx.read_json()
            data, tgc_token, max_age = auth_service.login(
                db,
                payload,
                client_ip=ctx.client_ip,
                user_agent=ctx.user_agent,
            )
            cookies = [make_tgc_cookie(tgc_token, max_age)] if tgc_token else []
            return json_response(success_response(data), 200, headers=rl_headers, cookies=cookies)

        if method == "POST" and path == "/api/auth/logout":
            raw_token = ctx.session_token()
            result = auth_service.logout_session(
                db,
                raw_token,
                client_ip=ctx.client_ip,
                user_agent=ctx.user_agent,
            )
            return json_response(success_response(result), 200, cookies=[make_clear_tgc_cookie()])

        if method == "POST" and path == "/api/auth/change-password":
            rl_headers, denied = self._check_rate_limit(
                db, ctx, "change_password", "rate_limit_change_password_per_minute"
            )
            if denied is not None:
                return denied
            raw_token = ctx.session_token()
            payload = ctx.read_json()
            result = auth_service.change_password(
                db,
                raw_token=raw_token,
                payload=payload,
                client_ip=ctx.client_ip,
                user_agent=ctx.user_agent,
            )
            return json_response(success_response(result), 200, headers=rl_headers, cookies=[make_clear_tgc_cookie()])

        # ---- Authenticated endpoints (full SSO session required) ----
        resolved = auth_service.resolve_session(db, ctx.session_token(), allow_password_change_only=False)
        if resolved is None:
            return json_response(error_response("未登录或会话已过期", 401), 401)
        cas_sess, current_user, policy = resolved

        if method == "GET" and path == "/api/auth/me":
            return json_response(success_response(auth_service.serialize_auth_user(current_user, policy)))

        if method == "PUT" and path == "/api/auth/default-subsystem":
            payload = ctx.read_json()
            sub_id = payload.get("subsystem_id")
            result = auth_service.update_default_subsystem(
                db,
                user_id=current_user.id,
                subsystem_id=str(sub_id).strip() if sub_id else None,
            )
            return json_response(success_response(result))

        if method == "PUT" and path == "/api/auth/profile":
            result = auth_service.update_own_profile(
                db,
                user_id=current_user.id,
                payload=ctx.read_json(),
                client_ip=ctx.client_ip,
                user_agent=ctx.user_agent,
            )
            return json_response(success_response(result))

        # ---- Portal endpoints ----
        if method == "GET" and path == "/api/portal/overview":
            return json_response(success_response(subsystem_service.get_portal_overview(db, current_user.id)))

        if method == "POST" and path == "/api/portal/launch":
            payload = ctx.read_json()
            subsystem_id = str(payload.get("subsystem_id") or "").strip()
            shortcut_id = str(payload.get("shortcut_id") or "").strip() or None
            if not subsystem_id:
                return json_response(error_response("缺少 subsystem_id", 400), 400)
            result = subsystem_service.launch_subsystem(
                db,
                cas_session=cas_sess,
                user_id=current_user.id,
                subsystem_id=subsystem_id,
                shortcut_id=shortcut_id,
                client_ip=ctx.client_ip,
                user_agent=ctx.user_agent,
            )
            return json_response(success_response(result))

        # ---- Admin endpoints (super admin required) ----
        if path.startswith("/api/admin"):
            if not current_user.is_super_admin:
                return json_response(error_response("需要超级管理员权限", 403), 403)
            return self._handle_admin(ctx, db, current_user, cas_sess, path)

        return json_response(error_response("接口不存在", 404), 404)

    def _handle_admin(self, ctx: RequestContext, db, actor: User, current_session: CasSession, path: str) -> ResponseSpec:
        method = ctx.method
        audit_ctx = {
            "actor_user_id": actor.id,
            "actor_username": actor.username,
            "client_ip": ctx.client_ip,
            "user_agent": ctx.user_agent,
        }

        if method == "GET" and path == "/api/admin/overview":
            return json_response(success_response(subsystem_service.get_admin_overview(db)))

        # ---- Users ----
        if path == "/api/admin/users":
            if method == "GET":
                page, page_size = self._page_params(ctx)
                result = user_service.list_users(
                    db,
                    page=page,
                    page_size=page_size,
                    keyword=ctx.query("keyword"),
                    status=ctx.query("status"),
                    security_filter=ctx.query("security_filter"),
                )
                return json_response(success_response(result))
            if method == "POST":
                result = user_service.create_user(db, ctx.read_json(), **audit_ctx)
                return json_response(success_response(result), 201)

        if path.startswith("/api/admin/users/"):
            parts = path.strip("/").split("/")
            # ["api", "admin", "users", "<id>", optional_action]
            if len(parts) < 4:
                return json_response(error_response("接口不存在", 404), 404)
            uid = parts[3]
            if len(parts) == 4:
                if method == "PUT":
                    return json_response(success_response(user_service.update_user(db, uid, ctx.read_json(), **audit_ctx)))
                if method == "DELETE":
                    return json_response(success_response(user_service.delete_user(db, uid, **audit_ctx)))
            elif len(parts) == 5 and method == "POST":
                action = parts[4]
                if action == "reset-password":
                    return json_response(
                        success_response(user_service.reset_user_password(db, uid, ctx.read_json(), **audit_ctx))
                    )
                if action == "unlock":
                    return json_response(success_response(user_service.unlock_user(db, uid, **audit_ctx)))
                if action == "force-password-change":
                    return json_response(success_response(user_service.force_password_change(db, uid, **audit_ctx)))
                if action == "revoke-sessions":
                    return json_response(success_response(user_service.revoke_user_sessions(db, uid, **audit_ctx)))

        # ---- Subsystems ----
        if path == "/api/admin/subsystems":
            if method == "GET":
                items = subsystem_service.list_subsystems(
                    db, keyword=ctx.query("keyword"), status=ctx.query("status")
                )
                return json_response(success_response({"items": items, "total": len(items)}))
            if method == "POST":
                result = subsystem_service.create_subsystem(db, ctx.read_json(), **audit_ctx)
                return json_response(success_response(result), 201)

        if path.startswith("/api/admin/subsystems/"):
            parts = path.strip("/").split("/")
            if len(parts) < 4:
                return json_response(error_response("接口不存在", 404), 404)
            sid = parts[3]
            if len(parts) == 4:
                if method == "PUT":
                    return json_response(
                        success_response(subsystem_service.update_subsystem(db, sid, ctx.read_json(), **audit_ctx))
                    )
                if method == "DELETE":
                    return json_response(success_response(subsystem_service.delete_subsystem(db, sid, **audit_ctx)))
            elif len(parts) == 5 and method == "POST" and parts[4] == "rotate-secret":
                return json_response(
                    success_response(subsystem_service.rotate_subsystem_secret(db, sid, **audit_ctx))
                )

        # ---- Shortcuts ----
        if path == "/api/admin/shortcuts":
            if method == "GET":
                items = subsystem_service.list_shortcuts(db, subsystem_id=ctx.query("subsystem_id"))
                return json_response(success_response({"items": items, "total": len(items)}))
            if method == "POST":
                result = subsystem_service.create_shortcut(db, ctx.read_json(), **audit_ctx)
                return json_response(success_response(result), 201)

        if path.startswith("/api/admin/shortcuts/"):
            parts = path.strip("/").split("/")
            if len(parts) == 4:
                sc_id = parts[3]
                if method == "PUT":
                    return json_response(
                        success_response(subsystem_service.update_shortcut(db, sc_id, ctx.read_json(), **audit_ctx))
                    )
                if method == "DELETE":
                    return json_response(success_response(subsystem_service.delete_shortcut(db, sc_id, **audit_ctx)))

        # ---- Active SSO Sessions ----
        if method == "GET" and path == "/api/admin/sessions":
            page, page_size = self._page_params(ctx)
            result = subsystem_service.list_active_sessions(
                db,
                page=page,
                page_size=page_size,
                keyword=ctx.query("keyword"),
                status=ctx.query("status", "active"),
                current_session_id=current_session.id,
            )
            return json_response(success_response(result))

        if path.startswith("/api/admin/sessions/"):
            parts = path.strip("/").split("/")
            if len(parts) == 4 and method == "DELETE":
                return json_response(
                    success_response(subsystem_service.revoke_session_by_id(db, parts[3], **audit_ctx))
                )

        # ---- Audit Logs ----
        if method == "GET" and path == "/api/admin/audit-logs":
            page, page_size = self._page_params(ctx)
            result = audit_service.list_audit_logs(
                db,
                page=page,
                page_size=page_size,
                keyword=ctx.query("keyword"),
                action=ctx.query("action"),
                status=ctx.query("status"),
                start_time=ctx.query("start_time") or None,
                end_time=ctx.query("end_time") or None,
            )
            return json_response(success_response(result))

        # ---- Static Assets Directory Scanner ----
        if method == "GET" and path == "/api/admin/assets":
            return json_response(success_response(asset_service.list_assets(ctx.query("category", "backgrounds"))))

        # ---- Settings ----
        if path == "/api/admin/settings":
            if method == "GET":
                return json_response(success_response(config_service.get_all_settings(db)))
            if method == "PUT":
                return json_response(
                    success_response(config_service.update_settings(db, ctx.read_json(), **audit_ctx))
                )

        return json_response(error_response("接口不存在", 404), 404)

    @staticmethod
    def _check_rate_limit(db, ctx: RequestContext, scope: str, policy_key: str):
        policy = config_service.get_security_policy(db)
        limit = int(policy.get(policy_key, 10))
        decision = rate_limiter.check(scope, ctx.client_ip, limit=limit, window_seconds=60)
        hdrs = decision.headers()
        if not decision.allowed:
            audit_service.record_audit(
                db,
                action="security.rate_limited",
                target_type="endpoint",
                target_id=ctx.path[:64],
                status="failure",
                client_ip=ctx.client_ip,
                user_agent=ctx.user_agent,
                detail={"scope": scope, "limit_per_minute": limit, "retry_after": decision.retry_after},
            )
            msg = f"请求过于频繁，请在 {decision.retry_after} 秒后再试"
            return hdrs, json_response(
                error_response(msg, 429, data={"rate_limited": True, "retry_after": decision.retry_after}),
                429,
                headers=hdrs,
            )
        return hdrs, None

    @staticmethod
    def _page_params(ctx: RequestContext) -> Tuple[int, int]:
        try:
            page = max(1, int(ctx.query("page", "1")))
        except ValueError:
            page = 1
        try:
            page_size = max(1, min(100, int(ctx.query("page_size", "20"))))
        except ValueError:
            page_size = 20
        return page, page_size

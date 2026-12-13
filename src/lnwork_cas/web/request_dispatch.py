# -*- coding: utf-8 -*-
"""Asynchronous Twisted Resource base offloading blocking DB/crypto work to a threadpool."""

from __future__ import annotations

import logging
from typing import Dict, List
from urllib.parse import unquote

from twisted.internet import threads
from twisted.web.resource import Resource
from twisted.web.server import NOT_DONE_YET

from lnwork_cas.config import conf
from lnwork_cas.responses import error_response
from lnwork_cas.services.errors import ServiceError
from lnwork_cas.web.helpers import (
    MAX_REQUEST_BODY_BYTES,
    RequestContext,
    ResponseSpec,
    apply_security_headers,
    extract_client_ip,
    format_set_cookie,
    json_response,
)

logger = logging.getLogger("lnwork_cas")


def _extract_context(request, method: str) -> RequestContext:
    raw = request.content.read() if request.content is not None else b""
    path = unquote(request.path.decode("utf-8", errors="replace"))

    query_args: Dict[str, List[str]] = {}
    for k, vals in getattr(request, "args", {}).items():
        key = k.decode("utf-8", errors="replace") if isinstance(k, bytes) else str(k)
        query_args[key] = [
            v.decode("utf-8", errors="replace") if isinstance(v, bytes) else str(v) for v in vals
        ]

    headers: Dict[str, str] = {}
    raw_headers = getattr(request, "requestHeaders", None)
    if raw_headers is not None:
        for name, values in raw_headers.getAllRawHeaders():
            if values:
                k_str = name.decode("latin-1").lower()
                headers[k_str] = values[0].decode("latin-1")

    cookies: Dict[str, str] = {}
    for k, v in getattr(request, "received_cookies", {}).items():
        ck = k.decode("latin-1") if isinstance(k, bytes) else str(k)
        cv = v.decode("latin-1") if isinstance(v, bytes) else str(v)
        cookies[ck] = cv

    client = request.getClientAddress()
    remote_host = getattr(client, "host", "")
    client_ip = extract_client_ip(headers, remote_host)
    user_agent = headers.get("user-agent", "")[:512]

    return RequestContext(
        method=method,
        path=path,
        raw_body=raw,
        query_args=query_args,
        headers=headers,
        cookies=cookies,
        client_ip=client_ip,
        user_agent=user_agent,
    )


class AsyncResource(Resource):
    isLeaf = True

    def render_OPTIONS(self, request):
        origin = (request.getHeader(b"Origin") or b"").decode("latin-1").strip().rstrip("/")
        apply_security_headers(request, origin=origin)
        if origin and origin in conf.cors_allowed_origins:
            request.setHeader(b"access-control-allow-methods", b"GET, POST, PUT, PATCH, DELETE, OPTIONS")
            req_headers = request.getHeader(b"Access-Control-Request-Headers")
            if req_headers:
                request.setHeader(b"access-control-allow-headers", req_headers)
        request.setResponseCode(204)
        return b""

    def render_GET(self, request):
        return self._dispatch_async(request, "GET")

    def render_POST(self, request):
        return self._dispatch_async(request, "POST")

    def render_PUT(self, request):
        return self._dispatch_async(request, "PUT")

    def render_PATCH(self, request):
        return self._dispatch_async(request, "PATCH")

    def render_DELETE(self, request):
        return self._dispatch_async(request, "DELETE")

    def _dispatch_async(self, request, method: str):
        ctx = _extract_context(request, method)
        origin = ctx.header("origin")
        disconnected = [False]

        def connection_lost(_failure):
            disconnected[0] = True
            return None

        request.notifyFinish().addErrback(connection_lost)

        def work() -> ResponseSpec:
            return self.handle_sync(ctx)

        def ok(spec: ResponseSpec) -> None:
            if disconnected[0] or request.finished:
                return
            request.setResponseCode(spec.status)
            request.setHeader(b"content-type", spec.content_type.encode("latin-1"))
            apply_security_headers(request, origin=origin)
            for hk, hv in spec.headers.items():
                request.setHeader(hk.encode("latin-1"), hv.encode("latin-1"))
            for cookie in spec.cookies:
                request.responseHeaders.addRawHeader(b"Set-Cookie", format_set_cookie(cookie))
            request.write(spec.body)
            request.finish()

        def err(failure) -> None:
            logger.error("Worker failed on %s %s: %s", method, ctx.path, failure)
            if disconnected[0] or request.finished:
                return
            body = error_response("服务器内部错误", 500).encode("utf-8")
            request.setResponseCode(500)
            request.setHeader(b"content-type", b"application/json; charset=utf-8")
            apply_security_headers(request, origin=origin)
            request.write(body)
            request.finish()

        threads.deferToThread(work).addCallbacks(ok, err)
        return NOT_DONE_YET

    def handle_sync(self, ctx: RequestContext) -> ResponseSpec:
        """Synchronous entrypoint (also called directly in unit tests)."""
        if len(ctx.raw_body) > MAX_REQUEST_BODY_BYTES:
            return json_response(error_response("请求体过大", 413), 413)
        try:
            return self._handle(ctx)
        except ServiceError as exc:
            return json_response(error_response(exc.message, exc.code, data=exc.data), exc.status)
        except ValueError as exc:
            return json_response(error_response(str(exc), 400), 400)
        except Exception as exc:
            logger.exception("Unhandled error on %s %s: %s", ctx.method, ctx.path, exc)
            return json_response(error_response("服务器内部错误", 500), 500)

    def _handle(self, ctx: RequestContext) -> ResponseSpec:
        raise NotImplementedError

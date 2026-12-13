# -*- coding: utf-8 -*-
"""Request/response helpers, cookies, and security headers for Twisted web."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from lnwork_cas.config import conf

CAS_TGC_COOKIE = "CAS_TGC"
MAX_REQUEST_BODY_BYTES = 1024 * 1024  # 1 MiB


@dataclass
class CookieDirective:
    name: str
    value: str
    max_age: Optional[int] = None
    path: str = "/"
    http_only: bool = True
    secure: bool = False
    same_site: str = "Lax"


@dataclass
class ResponseSpec:
    body: bytes = b""
    status: int = 200
    content_type: str = "application/json; charset=utf-8"
    headers: Dict[str, str] = field(default_factory=dict)
    cookies: List[CookieDirective] = field(default_factory=list)


@dataclass
class RequestContext:
    method: str
    path: str
    raw_body: bytes
    query_args: Dict[str, List[str]]
    headers: Dict[str, str]
    cookies: Dict[str, str]
    client_ip: str
    user_agent: str

    def query(self, key: str, default: str = "") -> str:
        values = self.query_args.get(key)
        if not values:
            return default
        return values[0]

    def header(self, name: str, default: str = "") -> str:
        return self.headers.get(name.lower(), default)

    def cookie(self, name: str, default: str = "") -> str:
        return self.cookies.get(name, default)

    def bearer_token(self) -> str:
        auth = self.header("authorization")
        if auth.startswith("Bearer "):
            return auth[7:].strip()
        return ""

    def session_token(self) -> str:
        """Prefer Bearer header (explicit API calls), fallback to HttpOnly CAS_TGC cookie."""
        return self.bearer_token() or self.cookie(CAS_TGC_COOKIE)

    def read_json(self) -> Dict[str, Any]:
        if not self.raw_body:
            return {}
        try:
            data = json.loads(self.raw_body.decode("utf-8"))
        except Exception as exc:
            raise ValueError("请求体不是合法的 JSON") from exc
        if not isinstance(data, dict):
            raise ValueError("JSON 请求体必须为对象")
        return data


def json_response(
    payload: str,
    status: int = 200,
    *,
    headers: Optional[Dict[str, str]] = None,
    cookies: Optional[List[CookieDirective]] = None,
) -> ResponseSpec:
    return ResponseSpec(
        body=payload.encode("utf-8"),
        status=status,
        content_type="application/json; charset=utf-8",
        headers=dict(headers or {}),
        cookies=list(cookies or []),
    )


def redirect_response(location: str, status: int = 302, *, cookies: Optional[List[CookieDirective]] = None) -> ResponseSpec:
    return ResponseSpec(
        body=b"",
        status=status,
        content_type="text/plain; charset=utf-8",
        headers={"Location": location},
        cookies=list(cookies or []),
    )


def make_tgc_cookie(token: str, max_age: int) -> CookieDirective:
    return CookieDirective(
        name=CAS_TGC_COOKIE,
        value=token,
        max_age=max_age,
        path="/",
        http_only=True,
        secure=conf.cookie_secure,
        same_site="Lax",
    )


def make_clear_tgc_cookie() -> CookieDirective:
    return CookieDirective(
        name=CAS_TGC_COOKIE,
        value="",
        max_age=0,
        path="/",
        http_only=True,
        secure=conf.cookie_secure,
        same_site="Lax",
    )


def extract_client_ip(headers: Dict[str, str], remote_host: str) -> str:
    hops = conf.trusted_proxy_hops
    if hops > 0:
        xff = headers.get("x-forwarded-for", "").strip()
        if xff:
            parts = [p.strip() for p in xff.split(",") if p.strip()]
            if parts:
                idx = max(0, len(parts) - hops)
                return parts[idx][:64]
        xri = headers.get("x-real-ip", "").strip()
        if xri:
            return xri[:64]
    return (remote_host or "unknown")[:64]


def format_set_cookie(directive: CookieDirective) -> bytes:
    parts = [f"{directive.name}={directive.value}", f"Path={directive.path}"]
    if directive.max_age is not None:
        parts.append(f"Max-Age={int(directive.max_age)}")
    if directive.http_only:
        parts.append("HttpOnly")
    if directive.secure:
        parts.append("Secure")
    if directive.same_site:
        parts.append(f"SameSite={directive.same_site}")
    return "; ".join(parts).encode("latin-1")


def apply_security_headers(request, *, origin: str = "") -> None:
    request.setHeader(b"x-content-type-options", b"nosniff")
    request.setHeader(b"x-frame-options", b"DENY")
    request.setHeader(b"referrer-policy", b"strict-origin-when-cross-origin")
    request.setHeader(b"cache-control", b"no-store")
    if origin and origin.rstrip("/") in conf.cors_allowed_origins:
        request.setHeader(b"access-control-allow-origin", origin.rstrip("/").encode("latin-1"))
        request.setHeader(b"access-control-allow-credentials", b"true")
        request.setHeader(b"vary", b"Origin")

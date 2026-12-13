# -*- coding: utf-8 -*-
"""Serve built Vue 3 SPA shell and static assets."""

from __future__ import annotations

import json
from pathlib import Path

from twisted.web import resource as tw_resource, static
from twisted.web.resource import Resource

from lnwork_cas.db import get_database
from lnwork_cas.services import config_service


class AssetsFile(static.File):
    """Static asset server for deployment-managed backgrounds & icons (no directory listing)."""

    def directoryListing(self):
        return tw_resource.ForbiddenResource("Directory listing is disabled")

    def render_GET(self, request):
        request.setHeader(b"x-content-type-options", b"nosniff")
        request.setHeader(b"cache-control", b"public, max-age=3600")
        return super().render_GET(request)


class UiFile(static.File):
    """Vite hashed assets are cached immutably; HTML is never cached."""

    def render_GET(self, request):
        request.setHeader(b"x-content-type-options", b"nosniff")
        request.setHeader(b"x-frame-options", b"DENY")
        request.setHeader(b"referrer-policy", b"strict-origin-when-cross-origin")
        if self.path.endswith(".html"):
            cache_control = b"no-store"
        elif Path(self.path).parent.name == "assets":
            cache_control = b"public, max-age=31536000, immutable"
        else:
            cache_control = b"public, max-age=86400"
        request.setHeader(b"cache-control", cache_control)
        return super().render_GET(request)


class SpaShellResource(Resource):
    isLeaf = True

    def __init__(self) -> None:
        super().__init__()
        self._html_path = Path(__file__).resolve().parents[1] / "ui" / "index.html"

    def render_GET(self, request):
        request.setHeader(b"content-type", b"text/html; charset=utf-8")
        request.setHeader(b"cache-control", b"no-store")
        request.setHeader(b"x-content-type-options", b"nosniff")
        request.setHeader(b"x-frame-options", b"DENY")
        if not self._html_path.is_file():
            request.setResponseCode(503)
            return (
                "<!doctype html><html lang='zh-CN'><meta charset='utf-8'>"
                "<title>领数云统一身份认证</title>"
                "<h1>前端尚未构建</h1>"
                "<p>请在 frontend 目录执行 npm install 与 npm run build 后再访问。</p></html>"
            ).encode("utf-8")
        html = self._html_path.read_text(encoding="utf-8")
        try:
            public_cfg = config_service.get_public_config(get_database())
            safe_json = (
                json.dumps(public_cfg, ensure_ascii=False)
                .replace("<", "\\u003c")
                .replace(">", "\\u003e")
                .replace("&", "\\u0026")
            )
            inject = f"<script>window.__CAS_BOOTSTRAP__={safe_json};</script>"
            site_title = str(public_cfg.get("branding", {}).get("site_title") or "").strip()
            if site_title and "<title>" in html and "</title>" in html:
                start = html.index("<title>")
                end = html.index("</title>", start) + len("</title>")
                escaped_title = (
                    site_title.replace("&", "&amp;")
                    .replace("<", "&lt;")
                    .replace(">", "&gt;")
                )
                html = html[:start] + f"<title>{escaped_title}</title>" + html[end:]
            if "</head>" in html:
                html = html.replace("</head>", f"{inject}</head>", 1)
            else:
                html = inject + html
        except Exception:
            pass
        return html.encode("utf-8")

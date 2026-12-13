# -*- coding: utf-8 -*-
"""Download Zitonggou Reservoir theme backgrounds, UI sprites, and subsystem/shortcut icons locally."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import urllib3

ORIGIN = "http://112.195.133.69:9500"

ROOT = Path(__file__).resolve().parents[1]
BG_DIR = ROOT / "data" / "assets" / "backgrounds"
ICON_DIR = ROOT / "data" / "assets" / "icons"
THEME_ASSETS_DIR = ROOT / "frontend" / "src" / "themes" / "zitonggou" / "assets"

DOWNLOADS = [
    # Backgrounds -> data/assets/backgrounds/
    (f"{ORIGIN}/cas_server/static/img/bg.png", BG_DIR / "zitonggou-login-bg.png"),
    (f"{ORIGIN}/cas_server/static/img/home-bg.jpg", BG_DIR / "zitonggou-portal-bg.jpg"),
    (f"{ORIGIN}/cas_server/static/img/video-bg-1.mp4", BG_DIR / "zitonggou-portal-video.mp4"),
    # Theme-specific chrome sprites -> frontend/src/themes/zitonggou/assets/
    (f"{ORIGIN}/cas_server/static/img/suining-logo.jpg", THEME_ASSETS_DIR / "suining-logo.jpg"),
    (f"{ORIGIN}/cas_server/static/img/tourist-center.png", THEME_ASSETS_DIR / "tourist-center.png"),
    (f"{ORIGIN}/cas_server/static/img/icon-username.png", THEME_ASSETS_DIR / "icon-username.png"),
    (f"{ORIGIN}/cas_server/static/img/icon-password.png", THEME_ASSETS_DIR / "icon-password.png"),
    (f"{ORIGIN}/cas_server/static/img/icon-captcha.png", THEME_ASSETS_DIR / "icon-captcha.png"),
    # Subsystem icons -> data/assets/icons/
    (f"{ORIGIN}/api/minio/cgi/redirect_url?file_id=sys/72e55af00a7baa2980cc43abbb2bc607.png", ICON_DIR / "sub-eng-cockpit.png"),
    (f"{ORIGIN}/api/minio/cgi/redirect_url?file_id=sys/bc5784f863eec84e4e3e22ca44218eef.png", ICON_DIR / "sub-eng-manage.png"),
    (f"{ORIGIN}/api/minio/cgi/redirect_url?file_id=sys/4899b13d6727e649733ed50ffff5021d.png", ICON_DIR / "sub-dispatch-ops.png"),
    (f"{ORIGIN}/api/minio/cgi/redirect_url?file_id=sys/492492948bbc35d29dd17b6011123e8c.ico", ICON_DIR / "sub-ai-assistant.ico"),
    # Shortcut icons -> data/assets/icons/
    (f"{ORIGIN}/api/minio/cgi/redirect_url?file_id=sys/bac8517625fd8676ddb0144b270cc4eb.png", ICON_DIR / "sc-project.png"),
    (f"{ORIGIN}/api/minio/cgi/redirect_url?file_id=sys/dfdc08029fc805aa1a4adc35cff8c065.png", ICON_DIR / "sc-cockpit.png"),
    (f"{ORIGIN}/api/minio/cgi/redirect_url?file_id=sys/52d24ab82abfe765991ebcf2864f7a40.png", ICON_DIR / "sc-bim.png"),
    (f"{ORIGIN}/api/minio/cgi/redirect_url?file_id=sys/5ec9e62f189f6b5d98a3a0ec0fb35fb7.png", ICON_DIR / "sc-video-eng.png"),
    (f"{ORIGIN}/api/minio/cgi/redirect_url?file_id=sys/1dc96a8ce438ba338bc5422dbe80180b.png", ICON_DIR / "sc-disaster.png"),
    (f"{ORIGIN}/api/minio/cgi/redirect_url?file_id=sys/fd497e02183508c1cbd8ae102a381e71.png", ICON_DIR / "sc-immigration.png"),
    (f"{ORIGIN}/api/minio/cgi/redirect_url?file_id=sys/864f9871baf234868109f5996aaced39.png", ICON_DIR / "sc-system.png"),
    (f"{ORIGIN}/api/minio/cgi/redirect_url?file_id=sys/98113971b5c7e3d9b709defc07bcb569.png", ICON_DIR / "sc-irrigation-intro.png"),
    (f"{ORIGIN}/api/minio/cgi/redirect_url?file_id=sys/e9dab62e2a1fc40aa9278ee7ebe0ce37.png", ICON_DIR / "sc-onemap.png"),
    (f"{ORIGIN}/api/minio/cgi/redirect_url?file_id=sys/b0ed367c57465d6284acc8165a913fcb.png", ICON_DIR / "sc-flood.png"),
    (f"{ORIGIN}/api/minio/cgi/redirect_url?file_id=sys/0479b1da8dce2852a5fdf0a28e56d58c.png", ICON_DIR / "sc-dam-safety.png"),
    (f"{ORIGIN}/api/minio/cgi/redirect_url?file_id=sys/6d8affa9bb284474eea6b02ee7cc8272.png", ICON_DIR / "sc-inspection.png"),
    (f"{ORIGIN}/api/minio/cgi/redirect_url?file_id=sys/59030fd89c8f82b2e9bf4f6a8b47e91f.png", ICON_DIR / "sc-water-usage.png"),
    (f"{ORIGIN}/api/minio/cgi/redirect_url?file_id=sys/b1c34c0af0ba64aa4838eedfb87d2345.png", ICON_DIR / "sc-water-quality.png"),
    (f"{ORIGIN}/api/minio/cgi/redirect_url?file_id=sys/ac5004bba55d6a992bff764466caaef0.png", ICON_DIR / "sc-gate-control.png"),
]


def main() -> None:
    for stream in (sys.stdout, sys.stderr):
        if stream is not None and hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")

    http = urllib3.PoolManager(timeout=urllib3.Timeout(connect=10.0, read=60.0))
    ok = []
    failed = []

    for url, dest in DOWNLOADS:
        dest.parent.mkdir(parents=True, exist_ok=True)
        try:
            resp = http.request("GET", url, redirect=True)
            if resp.status == 200 and len(resp.data) > 0:
                dest.write_bytes(resp.data)
                ok.append({"file": str(dest.relative_to(ROOT)), "bytes": len(resp.data)})
            else:
                failed.append({"url": url, "dest": str(dest), "status": resp.status})
        except Exception as exc:
            failed.append({"url": url, "dest": str(dest), "error": str(exc)})

    print(json.dumps({"downloaded": len(ok), "failed": len(failed), "files": ok, "errors": failed}, ensure_ascii=False, indent=2))
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()

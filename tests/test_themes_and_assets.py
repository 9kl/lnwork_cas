# -*- coding: utf-8 -*-
"""Tests for static assets directory scanning, theme switching, per-theme backgrounds, and icon resolution."""

from __future__ import annotations

from pathlib import Path

from lnwork_cas.config import conf


def test_asset_directory_scan_and_security_filters(cas_env):
    client = cas_env["client"]
    admin_token = client.login_admin()

    assets_root = Path(conf.assets_dir)
    bg_dir = assets_root / "backgrounds"
    icon_dir = assets_root / "icons"

    # Put valid and invalid files in directories
    (bg_dir / "hero.jpg").write_bytes(b"\xff\xd8\xff\xe0fakejpg")
    (bg_dir / "loop.mp4").write_bytes(b"\x00\x00\x00\x18ftypmp42")
    (bg_dir / "evil.svg").write_text("<svg><script>alert(1)</script></svg>", encoding="utf-8")
    (bg_dir / ".hidden.png").write_bytes(b"hidden")
    (icon_dir / "app.png").write_bytes(b"\x89PNG\r\n\x1a\nfake")
    (icon_dir / "bad.mp4").write_bytes(b"not-allowed-for-icon")

    spec_bg, bg_res = client.call_api("GET", "/api/admin/assets", token=admin_token, query={"category": "backgrounds"})
    assert spec_bg.status == 200
    bg_items = bg_res["data"]["items"]
    names = [i["filename"] for i in bg_items]
    assert names == ["hero.jpg", "loop.mp4"]
    assert bg_items[0]["media_type"] == "image"
    assert bg_items[1]["media_type"] == "video"
    assert bg_items[0]["url"].startswith("/assets/backgrounds/hero.jpg?v=")

    spec_ic, ic_res = client.call_api("GET", "/api/admin/assets", token=admin_token, query={"category": "icons"})
    assert spec_ic.status == 200
    assert [i["filename"] for i in ic_res["data"]["items"]] == ["app.png"]


def test_theme_switching_and_per_theme_backgrounds_and_path_traversal_block(cas_env):
    client = cas_env["client"]
    admin_token = client.login_admin()

    assets_root = Path(conf.assets_dir)
    (assets_root / "backgrounds" / "water-login.png").write_bytes(b"png")
    (assets_root / "backgrounds" / "water-portal.mp4").write_bytes(b"mp4")
    (assets_root / "backgrounds" / "light-bg.jpg").write_bytes(b"jpg")
    (assets_root / "icons" / "cockpit.png").write_bytes(b"png")

    # Path traversal in filename must be rejected
    spec_bad, _ = client.call_api(
        "PUT",
        "/api/admin/settings",
        token=admin_token,
        body={"theme": {"backgrounds": {"zitonggou": {"login_bg": "../secret.png"}}}},
    )
    assert spec_bad.status == 400

    # Unsupported extension (.svg) must be rejected
    spec_svg, _ = client.call_api(
        "PUT",
        "/api/admin/settings",
        token=admin_token,
        body={"theme": {"backgrounds": {"zitonggou": {"login_bg": "xss.svg"}}}},
    )
    assert spec_svg.status == 400

    # Switch to zitonggou & bind its backgrounds + bind light-enterprise separately
    spec_ok, set_res = client.call_api(
        "PUT",
        "/api/admin/settings",
        token=admin_token,
        body={
            "theme": {
                "active_theme": "zitonggou",
                "backgrounds": {
                    "zitonggou": {"login_bg": "water-login.png", "portal_bg": "water-portal.mp4"},
                    "light-enterprise": {"login_bg": "light-bg.jpg", "portal_bg": ""},
                },
            }
        },
    )
    assert spec_ok.status == 200
    assert set_res["data"]["theme"]["active_theme"] == "zitonggou"

    # Public config reflects active theme + resolved URLs with ?v=mtime + media_type
    _, pub = client.call_api("GET", "/api/public/config")
    t = pub["data"]["theme"]
    assert t["active_theme"] == "zitonggou"
    assert t["login_bg_url"].startswith("/assets/backgrounds/water-login.png?v=")
    assert t["login_bg_type"] == "image"
    assert t["portal_bg_url"].startswith("/assets/backgrounds/water-portal.mp4?v=")
    assert t["portal_bg_type"] == "video"

    # Switch to light-enterprise -> automatically switches to light-enterprise's bound background
    client.call_api("PUT", "/api/admin/settings", token=admin_token, body={"theme": {"active_theme": "light-enterprise"}})
    _, pub2 = client.call_api("GET", "/api/public/config")
    assert pub2["data"]["theme"]["active_theme"] == "light-enterprise"
    assert pub2["data"]["theme"]["login_bg_url"].startswith("/assets/backgrounds/light-bg.jpg?v=")
    assert pub2["data"]["theme"]["portal_bg_url"] == ""

    # Subsystem with bare icon filename resolves to /assets/icons/cockpit.png?v=... in portal
    spec_sub, sub_res = client.call_api(
        "POST",
        "/api/admin/subsystems",
        token=admin_token,
        body={
            "app_code": "demo-icons",
            "name": "图标测试系统",
            "cas_callback_url": "https://demo.example.com/cb",
            "icon_url": "cockpit.png",
        },
    )
    assert spec_sub.status == 201
    assert sub_res["data"]["subsystem"]["icon_url"] == "cockpit.png"
    assert sub_res["data"]["subsystem"]["icon_resolved_url"].startswith("/assets/icons/cockpit.png?v=")

    _, portal = client.call_api("GET", "/api/portal/overview", token=admin_token)
    assert portal["data"]["theme"]["active_theme"] == "light-enterprise"
    assert portal["data"]["subsystems"][0]["icon_url"].startswith("/assets/icons/cockpit.png?v=")

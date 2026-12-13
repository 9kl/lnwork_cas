# -*- coding: utf-8 -*-
"""Live Twisted HTTP smoke test verifying RootResource serves SPA, /api, and /cas end-to-end."""

from __future__ import annotations

import json
import secrets
import socket
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import urllib3
import yaml

from lnwork_cas.security.sm2 import Sm2Cipher, generate_sm2_keypair


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def test_live_twisted_server_end_to_end(tmp_path: Path):
    port = _free_port()
    priv, pub = generate_sm2_keypair()
    cfg_file = tmp_path / "live.yml"
    db_file = tmp_path / "live.db"
    assets_dir = tmp_path / "assets"
    (assets_dir / "backgrounds").mkdir(parents=True, exist_ok=True)
    (assets_dir / "backgrounds" / "sample.png").write_bytes(b"\x89PNG\r\n\x1a\ntest")
    cfg_file.write_text(
        yaml.safe_dump(
            {
                "app": {"name": "lnwork_cas_live", "title": "CAS Live Smoke"},
                "server": {"host": "127.0.0.1", "web_port": port, "cookie_secure": False},
                "database": {"url": f"sqlite:///{db_file.as_posix()}"},
                "assets": {"dir": str(assets_dir), "url_prefix": "/assets"},
                "auth": {
                    "session_secret": secrets.token_hex(32),
                    "admin_username": "admin",
                    "admin_password": "Admin!Live#2026",
                    "admin_must_change_password": False,
                },
                "sm2": {"enabled": True, "private_key": priv, "public_key": pub},
            }
        ),
        encoding="utf-8",
    )

    proc = subprocess.Popen(
        [sys.executable, "-m", "lnwork_cas", "--config", str(cfg_file)],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    http = urllib3.PoolManager(retries=False)
    base = f"http://127.0.0.1:{port}"
    try:
        # Wait for Twisted server to come up
        ready = False
        for _ in range(40):
            if proc.poll() is not None:
                out = proc.stdout.read() if proc.stdout else ""
                raise AssertionError(f"Server exited early: {out}")
            try:
                r = http.request("GET", f"{base}/api/health", timeout=1.0)
                if r.status == 200:
                    ready = True
                    break
            except Exception:
                time.sleep(0.2)
        assert ready, "Twisted server did not become ready in time"

        # 1. SPA root HTML served with security headers
        r_root = http.request("GET", f"{base}/")
        assert r_root.status == 200
        assert b"<div id=\"app\">" in r_root.data
        assert r_root.headers.get("X-Content-Type-Options") == "nosniff"
        assert r_root.headers.get("X-Frame-Options") == "DENY"

        # 1b. Static /assets serving & directory listing protection
        r_asset = http.request("GET", f"{base}/assets/backgrounds/sample.png")
        assert r_asset.status == 200
        assert r_asset.headers.get("Cache-Control") == "public, max-age=3600"
        assert r_asset.headers.get("X-Content-Type-Options") == "nosniff"
        r_dir = http.request("GET", f"{base}/assets/backgrounds/")
        assert r_dir.status == 403

        # 2. Public config returns dynamic SM2 public key
        r_cfg = http.request("GET", f"{base}/api/public/config")
        assert r_cfg.status == 200
        cfg_json = json.loads(r_cfg.data.decode("utf-8"))
        assert cfg_json["data"]["sm2"]["enabled"] is True
        assert cfg_json["data"]["sm2"]["public_key"] == "04" + pub

        # 3. Login with SM2 encrypted credentials -> receives HttpOnly CAS_TGC cookie
        cipher = Sm2Cipher(pub, priv)
        r_login = http.request(
            "POST",
            f"{base}/api/auth/login",
            body=json.dumps(
                {
                    "username": cipher.encrypt_hex("admin"),
                    "password": cipher.encrypt_hex("Admin!Live#2026"),
                    "encrypted": True,
                }
            ).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        assert r_login.status == 200
        set_cookie = r_login.headers.get("Set-Cookie", "")
        assert "CAS_TGC=" in set_cookie and "HttpOnly" in set_cookie
        tgc_pair = set_cookie.split(";", 1)[0]

        # 4. Register subsystem via cookie auth & test real HTTP CAS 3.0 flow
        r_sub = http.request(
            "POST",
            f"{base}/api/admin/subsystems",
            body=json.dumps(
                {
                    "app_code": "demo-app",
                    "name": "Demo App",
                    "cas_callback_url": "https://demo.linkeddt.com/cas/callback",
                }
            ).encode("utf-8"),
            headers={"Content-Type": "application/json", "Cookie": tgc_pair},
        )
        assert r_sub.status == 201

        r_cas = http.request(
            "GET",
            f"{base}/cas/login?service=https://demo.linkeddt.com/cas/callback",
            headers={"Cookie": tgc_pair},
            redirect=False,
        )
        assert r_cas.status == 302
        ticket = parse_qs(urlparse(r_cas.headers["Location"]).query)["ticket"][0]

        r_val = http.request(
            "GET",
            f"{base}/cas/p3/serviceValidate?service=https://demo.linkeddt.com/cas/callback&ticket={ticket}&format=JSON",
        )
        assert r_val.status == 200
        val_json = json.loads(r_val.data.decode("utf-8"))
        assert val_json["serviceResponse"]["authenticationSuccess"]["user"] == "admin"
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()

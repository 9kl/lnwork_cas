# -*- coding: utf-8 -*-
"""Shared pytest fixtures for lnwork_cas."""

from __future__ import annotations

import json
import secrets
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pytest
import yaml

from lnwork_cas.config import conf
from lnwork_cas.db import Database, set_database_for_tests
from lnwork_cas.security.rate_limit import rate_limiter
from lnwork_cas.security.sm2 import Sm2Cipher, generate_sm2_keypair
from lnwork_cas.web.helpers import CAS_TGC_COOKIE, RequestContext, ResponseSpec
from lnwork_cas.web.resources.api import ApiResource
from lnwork_cas.web.resources.cas import CasProtocolResource


@pytest.fixture()
def cas_env(tmp_path: Path):
    priv, pub = generate_sm2_keypair()
    db_file = tmp_path / "test_cas.db"
    cfg_file = tmp_path / "config.yml"
    cfg_data = {
        "app": {"name": "lnwork_cas_test", "title": "CAS Test"},
        "server": {"host": "127.0.0.1", "web_port": 18443, "cookie_secure": False},
        "database": {"url": f"sqlite:///{db_file.as_posix()}"},
        "assets": {"dir": str(tmp_path / "assets"), "url_prefix": "/assets"},
        "auth": {
            "session_secret": secrets.token_hex(32),
            "admin_username": "admin",
            "admin_password": "Admin!Init#2026",
            "admin_must_change_password": False,
        },
        "sm2": {
            "enabled": True,
            "private_key": priv,
            "public_key": pub,
        },
        "cas": {
            "sso_session_ttl": 3600,
            "sso_remember_ttl": 86400,
            "service_ticket_ttl": 120,
            "password_change_token_ttl": 900,
            "slo_timeout": 1.0,
            "cleanup_interval": 60,
        },
        "security": {
            "password_min_length": 8,
            "password_max_length": 64,
            "password_max_age_days": 90,
            "password_warn_days": 14,
            "password_history_count": 3,
            "temp_password_length": 12,
            "temp_password_ttl_hours": 24,
            "captcha_threshold": 2,
            "captcha_ttl": 300,
            "lockout_threshold": 4,
            "lockout_duration_minutes": 30,
            "ip_rate_limit_max_failures": 50,
        },
    }
    cfg_file.write_text(yaml.safe_dump(cfg_data), encoding="utf-8")

    conf.reset_for_tests()
    rate_limiter.reset()
    conf.initialize(str(cfg_file), force=True)
    db = Database(conf.database_url, ensure_admin=True)
    set_database_for_tests(db)

    api = ApiResource()
    cas = CasProtocolResource()
    cipher = Sm2Cipher(pub, priv)

    class Client:
        def call_api(
            self,
            method: str,
            path: str,
            *,
            body: Optional[Dict[str, Any]] = None,
            query: Optional[Dict[str, str]] = None,
            token: str = "",
            cookie_tgc: str = "",
            client_ip: str = "127.0.0.1",
        ) -> Tuple[ResponseSpec, Dict[str, Any]]:
            raw = json.dumps(body).encode("utf-8") if body is not None else b""
            headers = {}
            if token:
                headers["authorization"] = f"Bearer {token}"
            cookies = {}
            if cookie_tgc:
                cookies[CAS_TGC_COOKIE] = cookie_tgc
            q = {k: [v] for k, v in (query or {}).items()}
            ctx = RequestContext(
                method=method,
                path=path,
                raw_body=raw,
                query_args=q,
                headers=headers,
                cookies=cookies,
                client_ip=client_ip,
                user_agent="pytest-client",
            )
            spec = api.handle_sync(ctx)
            data = json.loads(spec.body.decode("utf-8")) if spec.body else {}
            return spec, data

        def call_cas(
            self,
            method: str,
            path: str,
            *,
            body: Optional[Dict[str, Any]] = None,
            query: Optional[Dict[str, str]] = None,
            cookie_tgc: str = "",
            client_ip: str = "127.0.0.1",
        ) -> ResponseSpec:
            raw = json.dumps(body).encode("utf-8") if body is not None else b""
            cookies = {CAS_TGC_COOKIE: cookie_tgc} if cookie_tgc else {}
            q = {k: [v] for k, v in (query or {}).items()}
            ctx = RequestContext(
                method=method,
                path=path,
                raw_body=raw,
                query_args=q,
                headers={},
                cookies=cookies,
                client_ip=client_ip,
                user_agent="pytest-cas",
            )
            return cas.handle_sync(ctx)

        def encrypt(self, text: str) -> str:
            return cipher.encrypt_hex(text)

        def login_admin(self) -> str:
            spec, payload = self.call_api(
                "POST",
                "/api/auth/login",
                body={
                    "username": self.encrypt("admin"),
                    "password": self.encrypt("Admin!Init#2026"),
                    "encrypted": True,
                },
            )
            assert spec.status == 200 and payload["code"] == 0
            return payload["data"]["token"]

    yield {"db": db, "client": Client(), "cipher": cipher, "priv": priv, "pub": pub}

    set_database_for_tests(None)
    rate_limiter.reset()
    conf.reset_for_tests()

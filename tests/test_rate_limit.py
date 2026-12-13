# -*- coding: utf-8 -*-
"""Sliding-window rate limiter unit and HTTP endpoint tests."""

from __future__ import annotations

import json

from lnwork_cas.security.rate_limit import SlidingWindowRateLimiter


def test_sliding_window_unit_behavior():
    rl = SlidingWindowRateLimiter(max_keys=100)
    t = 1000.0
    d1 = rl.check("login", "1.1.1.1", limit=2, window_seconds=60, now=t)
    assert d1.allowed is True and d1.remaining == 1
    d2 = rl.check("login", "1.1.1.1", limit=2, window_seconds=60, now=t + 10)
    assert d2.allowed is True and d2.remaining == 0

    # 3rd request within window is blocked with accurate Retry-After (~50s)
    d3 = rl.check("login", "1.1.1.1", limit=2, window_seconds=60, now=t + 12)
    assert d3.allowed is False
    assert d3.retry_after == 48
    assert d3.headers()["Retry-After"] == "48"
    assert d3.headers()["X-RateLimit-Remaining"] == "0"

    # Different IP is unaffected
    other = rl.check("login", "2.2.2.2", limit=2, window_seconds=60, now=t + 12)
    assert other.allowed is True

    # After oldest timestamp slides out (t + 61), request is allowed again
    d4 = rl.check("login", "1.1.1.1", limit=2, window_seconds=60, now=t + 61)
    assert d4.allowed is True


def test_login_captcha_and_authorized_rate_limit_endpoints(cas_env):
    client = cas_env["client"]
    admin_token = client.login_admin()

    # Configure tight limits via admin settings API to verify dynamic runtime enforcement
    spec_cfg, _ = client.call_api(
        "PUT",
        "/api/admin/settings",
        token=admin_token,
        body={
            "security": {
                "rate_limit_login_per_minute": 2,
                "rate_limit_captcha_per_minute": 2,
                "rate_limit_change_password_per_minute": 2,
                "rate_limit_authorized_per_minute": 2,
            }
        },
    )
    assert spec_cfg.status == 200

    # 1. Login rate limit (per IP)
    ip_a = "10.0.0.11"
    for _ in range(2):
        spec, _ = client.call_api(
            "POST",
            "/api/auth/login",
            client_ip=ip_a,
            body={"username": client.encrypt("nobody"), "password": client.encrypt("Bad!1234"), "encrypted": True},
        )
        assert spec.status == 401

    spec_429, res_429 = client.call_api(
        "POST",
        "/api/auth/login",
        client_ip=ip_a,
        body={"username": client.encrypt("nobody"), "password": client.encrypt("Bad!1234"), "encrypted": True},
    )
    assert spec_429.status == 429
    assert int(spec_429.headers["Retry-After"]) >= 1
    assert spec_429.headers["X-RateLimit-Limit"] == "2"
    assert res_429["data"]["rate_limited"] is True
    assert res_429["data"]["retry_after"] >= 1

    # Another IP can still call login
    spec_other, _ = client.call_api(
        "POST",
        "/api/auth/login",
        client_ip="10.0.0.12",
        body={"username": client.encrypt("admin"), "password": client.encrypt("Admin!Init#2026"), "encrypted": True},
    )
    assert spec_other.status == 200

    # 2. Captcha endpoint rate limit
    ip_c = "10.0.0.21"
    assert client.call_api("GET", "/api/public/captcha", client_ip=ip_c)[0].status == 200
    assert client.call_api("GET", "/api/public/captcha", client_ip=ip_c)[0].status == 200
    cap_429, _ = client.call_api("GET", "/api/public/captcha", client_ip=ip_c)
    assert cap_429.status == 429
    assert int(cap_429.headers["Retry-After"]) >= 1

    # 3. /cas/authorized rate limit
    ip_auth = "10.0.0.31"
    for _ in range(2):
        s_auth = client.call_cas(
            "POST", "/cas/authorized", client_ip=ip_auth, body={"app_id": "x", "app_secret": "y"}
        )
        assert s_auth.status == 403
    s_auth_429 = client.call_cas(
        "POST", "/cas/authorized", client_ip=ip_auth, body={"app_id": "x", "app_secret": "y"}
    )
    assert s_auth_429.status == 429
    assert int(s_auth_429.headers["Retry-After"]) >= 1
    assert json.loads(s_auth_429.body)["retry_after"] >= 1

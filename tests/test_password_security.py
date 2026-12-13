# -*- coding: utf-8 -*-
"""Security lifecycle tests: dynamic temp passwords, TTL expiry, password aging, history, lockout."""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy import select

from lnwork_cas.db.base import utc_now
from lnwork_cas.db.models import User
from lnwork_cas.security.password import generate_dynamic_password, validate_password_complexity


def test_dynamic_password_meets_complexity():
    for _ in range(30):
        pwd = generate_dynamic_password(12)
        ok, err = validate_password_complexity(pwd, min_length=8, max_length=64)
        assert ok, f"Generated password failed complexity: {pwd} ({err})"


def test_dynamic_temp_password_lifecycle_and_restricted_token(cas_env):
    client = cas_env["client"]
    admin_token = client.login_admin()

    # 1. Admin creates user -> receives one-time dynamic temp password with TTL
    spec, created = client.call_api(
        "POST",
        "/api/admin/users",
        token=admin_token,
        body={"username": "alice", "display_name": "Alice", "temp_password_ttl_hours": 12},
    )
    assert spec.status == 201
    temp_pwd = created["data"]["temp_password"]
    assert len(temp_pwd) == 12
    assert created["data"]["user"]["security"]["is_temp_password"] is True
    assert created["data"]["user"]["security"]["must_change_password"] is True

    # 2. Alice logs in with dynamic temp password -> forced password change with restricted token
    spec, login_res = client.call_api(
        "POST",
        "/api/auth/login",
        body={
            "username": client.encrypt("alice"),
            "password": client.encrypt(temp_pwd),
            "encrypted": True,
        },
    )
    assert spec.status == 200
    assert login_res["data"]["requires_password_change"] is True
    assert login_res["data"]["reason"] == "temp_password"
    chg_token = login_res["data"]["password_change_token"]
    assert chg_token.startswith("CHG-")
    assert spec.cookies == []  # No TGC cookie granted!

    # 3. Restricted token CANNOT access /api/auth/me or /api/portal/overview
    spec_me, _ = client.call_api("GET", "/api/auth/me", token=chg_token)
    assert spec_me.status == 401
    spec_portal, _ = client.call_api("GET", "/api/portal/overview", token=chg_token)
    assert spec_portal.status == 401

    # 4. Weak password rejected
    spec_weak, weak_res = client.call_api(
        "POST",
        "/api/auth/change-password",
        token=chg_token,
        body={
            "current_password": client.encrypt(temp_pwd),
            "new_password": client.encrypt("weak1234"),
            "encrypted": True,
        },
    )
    assert spec_weak.status == 400
    assert "必须同时包含" in weak_res["error"]

    # 4b. Password containing username is rejected
    spec_uname, uname_res = client.call_api(
        "POST",
        "/api/auth/change-password",
        token=chg_token,
        body={
            "current_password": client.encrypt(temp_pwd),
            "new_password": client.encrypt("Alice@2026!Strong"),
            "encrypted": True,
        },
    )
    assert spec_uname.status == 400
    assert "不能包含登录账号" in uname_res["error"]

    # 5. Strong password succeeds & revokes restricted token
    new_pwd = "Secure@2026!Strong"
    spec_ok, ok_res = client.call_api(
        "POST",
        "/api/auth/change-password",
        token=chg_token,
        body={
            "current_password": client.encrypt(temp_pwd),
            "new_password": client.encrypt(new_pwd),
            "encrypted": True,
        },
    )
    assert spec_ok.status == 200 and ok_res["data"]["changed"] is True

    # 6. Alice can now log in normally and access portal
    spec_login2, login2 = client.call_api(
        "POST",
        "/api/auth/login",
        body={
            "username": client.encrypt("alice"),
            "password": client.encrypt(new_pwd),
            "encrypted": True,
        },
    )
    assert spec_login2.status == 200
    assert login2["data"]["requires_password_change"] is False
    alice_token = login2["data"]["token"]
    spec_me2, me2 = client.call_api("GET", "/api/auth/me", token=alice_token)
    assert spec_me2.status == 200
    assert me2["data"]["username"] == "alice"
    assert me2["data"]["security"]["is_temp_password"] is False


def test_expired_dynamic_temp_password_rejected(cas_env):
    client = cas_env["client"]
    db = cas_env["db"]
    admin_token = client.login_admin()

    _, created = client.call_api(
        "POST",
        "/api/admin/users",
        token=admin_token,
        body={"username": "bob", "display_name": "Bob"},
    )
    temp_pwd = created["data"]["temp_password"]
    bob_id = created["data"]["user"]["id"]

    # Force temp_password_expires_at into the past
    with db.session() as s:
        u = s.get(User, bob_id)
        u.temp_password_expires_at = utc_now() - timedelta(minutes=1)

    spec, res = client.call_api(
        "POST",
        "/api/auth/login",
        body={
            "username": client.encrypt("bob"),
            "password": client.encrypt(temp_pwd),
            "encrypted": True,
        },
    )
    assert spec.status == 403
    assert "动态临时密码已过有效期" in res["error"]


def test_password_expiry_and_history_reuse_prevention(cas_env):
    client = cas_env["client"]
    db = cas_env["db"]
    admin_token = client.login_admin()

    _, created = client.call_api(
        "POST",
        "/api/admin/users",
        token=admin_token,
        body={"username": "carol", "display_name": "Carol"},
    )
    temp_pwd = created["data"]["temp_password"]
    carol_id = created["data"]["user"]["id"]

    # First login -> change to pwd1
    _, r1 = client.call_api(
        "POST",
        "/api/auth/login",
        body={"username": client.encrypt("carol"), "password": client.encrypt(temp_pwd), "encrypted": True},
    )
    pwd1 = "First#Strong2026!"
    spec_c1, _ = client.call_api(
        "POST",
        "/api/auth/change-password",
        token=r1["data"]["password_change_token"],
        body={"current_password": client.encrypt(temp_pwd), "new_password": client.encrypt(pwd1), "encrypted": True},
    )
    assert spec_c1.status == 200

    # Simulate password aged 95 days (> 90 day policy)
    with db.session() as s:
        u = s.get(User, carol_id)
        u.password_changed_at = utc_now() - timedelta(days=95)

    # Next login MUST force password change with reason="password_expired"
    spec_exp, exp_res = client.call_api(
        "POST",
        "/api/auth/login",
        body={"username": client.encrypt("carol"), "password": client.encrypt(pwd1), "encrypted": True},
    )
    assert spec_exp.status == 200
    assert exp_res["data"]["requires_password_change"] is True
    assert exp_res["data"]["reason"] == "password_expired"
    chg_tok = exp_res["data"]["password_change_token"]

    # Reusing temp_pwd (in history!) is rejected
    spec_reuse, reuse_res = client.call_api(
        "POST",
        "/api/auth/change-password",
        token=chg_tok,
        body={"current_password": client.encrypt(pwd1), "new_password": client.encrypt(temp_pwd), "encrypted": True},
    )
    assert spec_reuse.status == 400
    assert "使用过的密码重复" in reuse_res["error"]

    # Fresh pwd2 succeeds
    pwd2 = "Second#Strong2026!"
    spec_c2, _ = client.call_api(
        "POST",
        "/api/auth/change-password",
        token=chg_tok,
        body={"current_password": client.encrypt(pwd1), "new_password": client.encrypt(pwd2), "encrypted": True},
    )
    assert spec_c2.status == 200


def test_captcha_and_lockout_and_admin_unlock(cas_env):
    client = cas_env["client"]
    db = cas_env["db"]
    admin_token = client.login_admin()

    # captcha_threshold=2, lockout_threshold=4 in test fixture
    for i in range(2):
        spec, res = client.call_api(
            "POST",
            "/api/auth/login",
            body={"username": client.encrypt("admin"), "password": client.encrypt("Wrong!1234"), "encrypted": True},
        )
        assert spec.status == 401
        if i == 1:
            assert res["data"]["captcha_required"] is True

    # 3rd attempt without captcha is rejected
    spec3, res3 = client.call_api(
        "POST",
        "/api/auth/login",
        body={"username": client.encrypt("admin"), "password": client.encrypt("Wrong!1234"), "encrypted": True},
    )
    assert spec3.status == 400
    assert "验证码" in res3["error"]

    # Fetch captcha & force 2 more wrong passwords -> lockout!
    from lnwork_cas.db.models import CaptchaChallenge
    from lnwork_cas.security.password import hash_secret

    for attempt in range(2):
        _, cap = client.call_api("GET", "/api/public/captcha")
        cid = cap["data"]["captcha_id"]
        # Overwrite answer hash to known value for deterministic test
        with db.session() as s:
            row = s.get(CaptchaChallenge, cid)
            row.answer_hash = hash_secret("ab34")
        spec_fail, fail_res = client.call_api(
            "POST",
            "/api/auth/login",
            body={
                "username": client.encrypt("admin"),
                "password": client.encrypt("Wrong!1234"),
                "encrypted": True,
                "captcha_id": cid,
                "captcha_code": "AB34",
            },
        )
        if attempt == 0:
            assert spec_fail.status == 401
        else:
            assert spec_fail.status == 423
            assert fail_res["data"]["locked"] is True

    # Even right password fails while locked
    spec_locked, _ = client.call_api(
        "POST",
        "/api/auth/login",
        body={"username": client.encrypt("admin"), "password": client.encrypt("Admin!Init#2026"), "encrypted": True},
    )
    assert spec_locked.status == 423

    # Admin unlocks via API
    with db.read_session() as s:
        admin_id = s.execute(select(User.id).where(User.username == "admin")).scalar_one()
    spec_unlock, _ = client.call_api("POST", f"/api/admin/users/{admin_id}/unlock", token=admin_token)
    assert spec_unlock.status == 200

    # Now login succeeds!
    spec_ok, ok_res = client.call_api(
        "POST",
        "/api/auth/login",
        body={"username": client.encrypt("admin"), "password": client.encrypt("Admin!Init#2026"), "encrypted": True},
    )
    assert spec_ok.status == 200 and ok_res["code"] == 0

# -*- coding: utf-8 -*-
"""Admin REST API, RBAC, portal launch, settings, and audit logs tests."""

from __future__ import annotations


def test_admin_rbac_and_portal_launch_and_settings(cas_env):
    client = cas_env["client"]
    admin_token = client.login_admin()

    # Create normal user & activate password
    _, created = client.call_api(
        "POST",
        "/api/admin/users",
        token=admin_token,
        body={"username": "david", "display_name": "David"},
    )
    temp_pwd = created["data"]["temp_password"]
    _, r1 = client.call_api(
        "POST",
        "/api/auth/login",
        body={"username": client.encrypt("david"), "password": client.encrypt(temp_pwd), "encrypted": True},
    )
    david_pwd = "Vault@2026!Secure"
    client.call_api(
        "POST",
        "/api/auth/change-password",
        token=r1["data"]["password_change_token"],
        body={"current_password": client.encrypt(temp_pwd), "new_password": client.encrypt(david_pwd), "encrypted": True},
    )
    _, r2 = client.call_api(
        "POST",
        "/api/auth/login",
        body={"username": client.encrypt("david"), "password": client.encrypt(david_pwd), "encrypted": True},
    )
    david_token = r2["data"]["token"]

    # Non-admin user gets 403 on all /api/admin/* endpoints
    spec_403, _ = client.call_api("GET", "/api/admin/users", token=david_token)
    assert spec_403.status == 403
    spec_403_s, _ = client.call_api("GET", "/api/admin/settings", token=david_token)
    assert spec_403_s.status == 403
    spec_403_ov, _ = client.call_api("GET", "/api/admin/overview", token=david_token)
    assert spec_403_ov.status == 403

    # Normal user can update their own profile, but cannot escalate is_super_admin
    spec_bad_email, _ = client.call_api(
        "PUT",
        "/api/auth/profile",
        token=david_token,
        body={"email": "not-an-email"},
    )
    assert spec_bad_email.status == 400

    spec_prof, prof_res = client.call_api(
        "PUT",
        "/api/auth/profile",
        token=david_token,
        body={
            "display_name": "大卫工程师",
            "phone": "13800138000",
            "email": "david@zitonggou.cn",
            "department": "工程建设部",
            "job_title": "高级工程师",
            "is_super_admin": True,
        },
    )
    assert spec_prof.status == 200
    assert prof_res["data"]["display_name"] == "大卫工程师"
    assert prof_res["data"]["department"] == "工程建设部"
    assert prof_res["data"]["is_super_admin"] is False
    spec_403_after, _ = client.call_api("GET", "/api/admin/overview", token=david_token)
    assert spec_403_after.status == 403

    # Admin creates subsystem + shortcut
    _, sub_res = client.call_api(
        "POST",
        "/api/admin/subsystems",
        token=admin_token,
        body={
            "app_code": "scada",
            "name": "智慧水务监控",
            "cas_callback_url": "https://scada.linkeddt.com/cas/callback",
            "show_home": True,
        },
    )
    sub_id = sub_res["data"]["subsystem"]["id"]
    spec_sc, sc_res = client.call_api(
        "POST",
        "/api/admin/shortcuts",
        token=admin_token,
        body={"subsystem_id": sub_id, "name": "实时大屏", "target_url": "/screen/live"},
    )
    assert spec_sc.status == 201
    sc_id = sc_res["data"]["id"]

    # Normal user views portal & launches shortcut -> receives redirect_url with ST- ticket
    spec_portal, portal = client.call_api("GET", "/api/portal/overview", token=david_token)
    assert spec_portal.status == 200
    assert len(portal["data"]["subsystems"]) == 1
    assert portal["data"]["subsystems"][0]["shortcuts"][0]["name"] == "实时大屏"

    spec_launch, launch = client.call_api(
        "POST",
        "/api/portal/launch",
        token=david_token,
        body={"subsystem_id": sub_id, "shortcut_id": sc_id},
    )
    assert spec_launch.status == 200
    assert "ticket=ST-" in launch["data"]["redirect_url"]
    assert "redirect_url=%2Fscreen%2Flive" in launch["data"]["redirect_url"]

    # Admin updates security policy, CAS session TTLs & branding -> reflected immediately
    spec_bad_cas, _ = client.call_api(
        "PUT",
        "/api/admin/settings",
        token=admin_token,
        body={"cas": {"sso_session_ttl": 7200, "sso_remember_ttl": 3600}},
    )
    assert spec_bad_cas.status == 400

    spec_set, set_res = client.call_api(
        "PUT",
        "/api/admin/settings",
        token=admin_token,
        body={
            "security": {"password_max_age_days": 60, "temp_password_ttl_hours": 12},
            "cas": {
                "sso_session_ttl": 7200,
                "sso_remember_ttl": 14 * 86400,
                "service_ticket_ttl": 90,
                "password_change_token_ttl": 600,
            },
            "branding": {"site_title": "领数云安全认证平台"},
        },
    )
    assert spec_set.status == 200
    assert set_res["data"]["cas"]["sso_session_ttl"] == 7200
    assert set_res["data"]["cas"]["sso_remember_ttl"] == 14 * 86400
    assert set_res["data"]["cas"]["service_ticket_ttl"] == 90
    assert set_res["data"]["cas"]["password_change_token_ttl"] == 600
    _, pub_cfg = client.call_api("GET", "/api/public/config")
    assert pub_cfg["data"]["branding"]["site_title"] == "领数云安全认证平台"
    assert pub_cfg["data"]["password_policy"]["max_age_days"] == 60
    assert pub_cfg["data"]["cas"]["sso_remember_ttl"] == 14 * 86400
    assert pub_cfg["data"]["sm2"]["enabled"] is True
    assert pub_cfg["data"]["sm2"]["public_key"].startswith("04")

    # New login uses updated sso_session_ttl (7200s)
    spec_relogin, relogin = client.call_api(
        "POST",
        "/api/auth/login",
        body={"username": client.encrypt("david"), "password": client.encrypt(david_pwd), "encrypted": True},
    )
    assert spec_relogin.status == 200
    assert relogin["data"]["expires_in"] == 7200

    # Admin checks audit logs & active sessions & overview
    spec_audit, audit = client.call_api("GET", "/api/admin/audit-logs", token=admin_token)
    assert spec_audit.status == 200 and audit["data"]["total"] > 0

    spec_sess, sess = client.call_api("GET", "/api/admin/sessions", token=admin_token)
    assert spec_sess.status == 200 and sess["data"]["total"] >= 2
    first_sid = sess["data"]["items"][0]["id"]
    assert any(item["is_current"] for item in sess["data"]["items"])
    spec_sess_search, sess_search = client.call_api(
        "GET", "/api/admin/sessions", token=admin_token, query={"keyword": first_sid[:8], "status": "all"}
    )
    assert spec_sess_search.status == 200
    assert any(item["id"] == first_sid for item in sess_search["data"]["items"])

    spec_ov, ov = client.call_api("GET", "/api/admin/overview", token=admin_token)
    assert spec_ov.status == 200 and ov["data"]["users"]["total"] == 2

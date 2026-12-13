# -*- coding: utf-8 -*-
"""Standard CAS 3.0 protocol compliance tests (/cas/login, /cas/p3/serviceValidate, /cas/logout, /cas/authorized)."""

from __future__ import annotations

import json
from datetime import timedelta
from urllib.parse import parse_qs, urlparse

from lnwork_cas.db.base import utc_now
from lnwork_cas.db.models import ServiceTicket


def _register_demo_subsystem(client, admin_token: str):
    spec, res = client.call_api(
        "POST",
        "/api/admin/subsystems",
        token=admin_token,
        body={
            "app_code": "erp-cloud",
            "name": "领数云 ERP",
            "cas_callback_url": "https://erp.linkeddt.com/cas/callback",
            "cas_login_url": "/dashboard",
            "slo_enabled": False,
            "show_home": True,
        },
    )
    assert spec.status == 201
    return res["data"]["subsystem"], res["data"]["app_secret"]


def test_cas_login_whitelist_and_gateway(cas_env):
    client = cas_env["client"]
    admin_token = client.login_admin()
    _register_demo_subsystem(client, admin_token)

    # Unauthorized service is rejected (open-redirect protection)
    spec_bad = client.call_cas("GET", "/cas/login", query={"service": "https://evil.example.com/steal"})
    assert spec_bad.status == 302
    assert "error=service_unauthorized" in spec_bad.headers["Location"]

    # Unauthenticated user with valid service redirects to SPA login preserving service
    svc = "https://erp.linkeddt.com/cas/callback?from=home"
    spec_login = client.call_cas("GET", "/cas/login", query={"service": svc})
    assert spec_login.status == 302
    assert spec_login.headers["Location"].startswith("/ui/#/login?service=")

    # CAS 3.0 gateway=true without SSO session redirects back to service without ticket
    spec_gw = client.call_cas("GET", "/cas/login", query={"service": svc, "gateway": "true"})
    assert spec_gw.status == 302
    assert spec_gw.headers["Location"] == svc


def test_cas_3_0_ticket_issue_validate_xml_json_and_replay_protection(cas_env):
    client = cas_env["client"]
    admin_token = client.login_admin()
    _register_demo_subsystem(client, admin_token)

    svc = "https://erp.linkeddt.com/cas/callback?tab=orders"

    # Authenticated user hits /cas/login with TGC cookie -> auto-issues ST ticket and 302 redirects
    spec_go = client.call_cas("GET", "/cas/login", query={"service": svc}, cookie_tgc=admin_token)
    assert spec_go.status == 302
    loc = spec_go.headers["Location"]
    parsed = urlparse(loc)
    qs = parse_qs(parsed.query)
    assert parsed.netloc == "erp.linkeddt.com"
    assert qs["tab"] == ["orders"]
    ticket = qs["ticket"][0]
    assert ticket.startswith("ST-")

    # Validate via CAS 3.0 XML (/cas/p3/serviceValidate)
    spec_val = client.call_cas("GET", "/cas/p3/serviceValidate", query={"service": svc, "ticket": ticket})
    assert spec_val.status == 200
    assert "application/xml" in spec_val.content_type
    xml_text = spec_val.body.decode("utf-8")
    assert "<cas:authenticationSuccess>" in xml_text
    assert "<cas:user>admin</cas:user>" in xml_text
    assert "<cas:attributes>" in xml_text
    assert "<cas:isSuperAdmin>true</cas:isSuperAdmin>" in xml_text

    # Replay same ticket -> INVALID_TICKET!
    spec_replay = client.call_cas("GET", "/cas/p3/serviceValidate", query={"service": svc, "ticket": ticket})
    assert spec_replay.status == 200
    assert 'code="INVALID_TICKET"' in spec_replay.body.decode("utf-8")

    # Issue a second ticket and validate with format=JSON (CAS 3.0 JSON)
    spec_go2 = client.call_cas("GET", "/cas/login", query={"service": svc}, cookie_tgc=admin_token)
    ticket2 = parse_qs(urlparse(spec_go2.headers["Location"]).query)["ticket"][0]

    # Service mismatch -> INVALID_SERVICE (and ticket is consumed!)
    spec_mismatch = client.call_cas(
        "GET",
        "/cas/p3/serviceValidate",
        query={"service": "https://erp.linkeddt.com/cas/callback?tab=other", "ticket": ticket2, "format": "JSON"},
    )
    data_mm = json.loads(spec_mismatch.body.decode("utf-8"))
    assert data_mm["serviceResponse"]["authenticationFailure"]["code"] == "INVALID_SERVICE"

    # Issue a third ticket -> valid CAS 3.0 JSON
    spec_go3 = client.call_cas("GET", "/cas/login", query={"service": svc}, cookie_tgc=admin_token)
    ticket3 = parse_qs(urlparse(spec_go3.headers["Location"]).query)["ticket"][0]
    spec_json = client.call_cas(
        "GET",
        "/cas/p3/serviceValidate",
        query={"service": svc, "ticket": ticket3, "format": "JSON"},
    )
    data_ok = json.loads(spec_json.body.decode("utf-8"))
    assert data_ok["serviceResponse"]["authenticationSuccess"]["user"] == "admin"
    assert data_ok["serviceResponse"]["authenticationSuccess"]["attributes"]["username"] == ["admin"]

    # CAS 1.0 plain text /cas/validate
    spec_go4 = client.call_cas("GET", "/cas/login", query={"service": svc}, cookie_tgc=admin_token)
    ticket4 = parse_qs(urlparse(spec_go4.headers["Location"]).query)["ticket"][0]
    spec_v1 = client.call_cas("GET", "/cas/validate", query={"service": svc, "ticket": ticket4})
    assert spec_v1.body.decode("utf-8") == "yes\nadmin\n"


def test_cas_expired_ticket_and_renew_and_logout(cas_env):
    client = cas_env["client"]
    db = cas_env["db"]
    admin_token = client.login_admin()
    _register_demo_subsystem(client, admin_token)
    svc = "https://erp.linkeddt.com/cas/callback"

    # renew=true forces login UI even with valid TGC cookie
    spec_renew = client.call_cas("GET", "/cas/login", query={"service": svc, "renew": "true"}, cookie_tgc=admin_token)
    assert spec_renew.status == 302
    assert "/ui/#/login?" in spec_renew.headers["Location"]
    assert "renew=true" in spec_renew.headers["Location"]

    # Issue ticket and expire it manually
    spec_go = client.call_cas("GET", "/cas/login", query={"service": svc}, cookie_tgc=admin_token)
    ticket = parse_qs(urlparse(spec_go.headers["Location"]).query)["ticket"][0]
    with db.session() as s:
        st = s.get(ServiceTicket, ticket)
        st.expires_at = utc_now() - timedelta(seconds=5)

    spec_val = client.call_cas("GET", "/cas/serviceValidate", query={"service": svc, "ticket": ticket})
    assert 'code="INVALID_TICKET"' in spec_val.body.decode("utf-8")

    # /cas/logout revokes TGC and clears cookie
    spec_out = client.call_cas("GET", "/cas/logout", cookie_tgc=admin_token)
    assert spec_out.status == 302
    assert any(c.max_age == 0 for c in spec_out.cookies)

    # Subsequent API call with revoked token returns 401
    spec_me, _ = client.call_api("GET", "/api/auth/me", token=admin_token)
    assert spec_me.status == 401


def test_cas_subsystem_authorized_endpoint(cas_env):
    client = cas_env["client"]
    admin_token = client.login_admin()
    sub, secret = _register_demo_subsystem(client, admin_token)

    # Valid credentials
    spec_ok = client.call_cas("POST", "/cas/authorized", body={"app_id": sub["app_code"], "app_secret": secret})
    assert spec_ok.status == 200
    assert json.loads(spec_ok.body)["authorized"] == 1

    # Wrong secret -> 403
    spec_bad = client.call_cas("POST", "/cas/authorized", body={"app_id": sub["app_code"], "app_secret": "wrong"})
    assert spec_bad.status == 403

    # Rotate secret -> old fails, new succeeds
    spec_rot, rot_data = client.call_api("POST", f"/api/admin/subsystems/{sub['id']}/rotate-secret", token=admin_token)
    assert spec_rot.status == 200
    new_secret = rot_data["data"]["app_secret"]
    assert client.call_cas("POST", "/cas/authorized", body={"app_id": sub["app_code"], "app_secret": secret}).status == 403
    assert client.call_cas("POST", "/cas/authorized", body={"app_id": sub["app_code"], "app_secret": new_secret}).status == 200

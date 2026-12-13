# -*- coding: utf-8 -*-
"""Import users, subsystems, and shortcuts exported from legacy lnwork_open into lnwork_cas."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

from sqlalchemy import select

from lnwork_cas.config import conf
from lnwork_cas.db import get_database
from lnwork_cas.db.models import Subsystem, SubsystemShortcut, User
from lnwork_cas.services import subsystem_service, user_service


def _resolve_icon_url(raw: str | None, source_origin: str) -> str:
    url = (raw or "").strip()
    if not url:
        return ""
    if url.startswith("http://") or url.startswith("https://"):
        return url
    if url.startswith("/") and source_origin:
        return source_origin.rstrip("/") + url
    return url


def run_import(
    input_path: Path,
    *,
    config_path: str | None = None,
    temp_password_ttl_hours: int = 168,
    credentials_out: Path | None = None,
) -> Dict[str, Any]:
    conf.initialize(config_path, force=True)
    db = get_database()

    data = json.loads(input_path.read_text(encoding="utf-8"))
    source_origin = str(data.get("source_origin") or "").strip().rstrip("/")
    raw_users: List[Dict[str, Any]] = data.get("users", [])
    raw_subsystems: List[Dict[str, Any]] = data.get("subsystems", [])
    raw_shortcuts: List[Dict[str, Any]] = data.get("shortcuts", [])

    audit_actor = {
        "actor_user_id": "migration",
        "actor_username": "migration",
        "client_ip": "127.0.0.1",
        "user_agent": "import_legacy_data",
    }

    # 1. Import Subsystems
    sub_id_map: Dict[str, str] = {}
    sub_created: List[Dict[str, Any]] = []
    sub_skipped = 0

    for idx, item in enumerate(raw_subsystems, start=1):
        legacy_id = str(item.get("id") or "")
        app_code = str(item.get("app_code") or f"app-{idx}").strip().lower()
        name = str(item.get("subsystem_name") or "").strip()
        callback_url = str(item.get("cas_callback_url") or "").strip()

        with db.read_session() as s:
            existing = s.execute(select(Subsystem).where(Subsystem.app_code == app_code)).scalar_one_or_none()
        if existing is not None:
            sub_id_map[legacy_id] = existing.id
            sub_skipped += 1
            continue

        res = subsystem_service.create_subsystem(
            db,
            {
                "app_code": app_code,
                "name": name,
                "description": str(item.get("remark") or "").strip(),
                "icon_url": _resolve_icon_url(item.get("subsystem_icon"), source_origin),
                "cas_callback_url": callback_url,
                "cas_login_url": str(item.get("cas_login_url") or "").strip(),
                "slo_enabled": False,
                "slo_url": "",
                "expires_at": item.get("expiration_date") or None,
                "show_home": int(item.get("show_home", 1)) == 1,
                "sort_order": int(item.get("order_num", idx)),
                "status": "active" if int(item.get("status", 1)) == 1 else "disabled",
            },
            **audit_actor,
        )
        new_sub = res["subsystem"]
        sub_id_map[legacy_id] = new_sub["id"]
        sub_created.append(
            {
                "app_code": new_sub["app_code"],
                "name": new_sub["name"],
                "cas_callback_url": new_sub["cas_callback_url"],
                "app_secret": res["app_secret"],
            }
        )

    # 2. Import Shortcuts (preserving order per subsystem)
    sc_created = 0
    sc_skipped = 0
    grouped_shortcuts: Dict[str, List[Dict[str, Any]]] = {}
    for sc in raw_shortcuts:
        grouped_shortcuts.setdefault(str(sc.get("subsystem_id") or ""), []).append(sc)

    for legacy_sub_id, sc_list in grouped_shortcuts.items():
        new_sub_id = sub_id_map.get(legacy_sub_id)
        if not new_sub_id:
            continue
        sc_list.sort(key=lambda x: (str(x.get("remark") or ""), str(x.get("shortcut_name") or "")))
        for idx, sc in enumerate(sc_list, start=1):
            sc_name = str(sc.get("shortcut_name") or "").strip()
            sc_url = str(sc.get("shortcut_url") or "").strip()
            with db.read_session() as s:
                dup = s.execute(
                    select(SubsystemShortcut).where(
                        SubsystemShortcut.subsystem_id == new_sub_id,
                        SubsystemShortcut.name == sc_name,
                        SubsystemShortcut.target_url == sc_url,
                    )
                ).scalar_one_or_none()
            if dup is not None:
                sc_skipped += 1
                continue
            subsystem_service.create_shortcut(
                db,
                {
                    "subsystem_id": new_sub_id,
                    "name": sc_name,
                    "target_url": sc_url,
                    "icon_url": _resolve_icon_url(sc.get("shortcut_icon"), source_origin),
                    "sort_order": idx * 10,
                    "status": "active" if int(sc.get("status", 1)) == 1 else "disabled",
                    "remark": str(sc.get("remark") or "").strip(),
                },
                **audit_actor,
            )
            sc_created += 1

    # 3. Import Users (with dynamic temporary passwords & TTL)
    users_created: List[Dict[str, Any]] = []
    users_skipped = 0
    for u in raw_users:
        username = str(u.get("login_name") or "").strip().lower()
        if not username:
            continue
        with db.read_session() as s:
            existing_u = s.execute(select(User).where(User.username == username)).scalar_one_or_none()
        if existing_u is not None:
            users_skipped += 1
            continue

        display_name = str(u.get("people_name") or username).strip()
        dept = str(u.get("department") or "").strip() or str(u.get("organization_name") or "").strip()
        job_title = str(u.get("post") or "").strip()
        phone = str(u.get("mobile_phone") or "").strip()
        remark_parts = []
        if u.get("remark"):
            remark_parts.append(str(u["remark"]).strip())
        if u.get("organization_type_name"):
            remark_parts.append(f"原机构类型：{u['organization_type_name']}")
        if u.get("system_role_name"):
            remark_parts.append(f"原系统角色：{u['system_role_name']}")
        if u.get("business_role_name_arr"):
            remark_parts.append(f"原业务角色：{','.join(u['business_role_name_arr'])}")

        res = user_service.create_user(
            db,
            {
                "username": username,
                "display_name": display_name,
                "phone": phone,
                "department": dept,
                "job_title": job_title,
                "is_super_admin": False,
                "temp_password_ttl_hours": temp_password_ttl_hours,
                "remark": "；".join(remark_parts),
            },
            **audit_actor,
        )
        if int(u.get("status", 1)) != 1:
            user_service.update_user(db, res["user"]["id"], {"status": "disabled"}, **audit_actor)
        users_created.append(
            {
                "username": username,
                "display_name": display_name,
                "department": dept,
                "phone": phone,
                "temp_password": res["temp_password"],
                "temp_password_expires_at": res["temp_password_expires_at"],
            }
        )

    if credentials_out is not None:
        credentials_out.parent.mkdir(parents=True, exist_ok=True)
        with credentials_out.open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(
                f,
                fieldnames=[
                    "username",
                    "display_name",
                    "department",
                    "phone",
                    "temp_password",
                    "temp_password_expires_at",
                ],
            )
            writer.writeheader()
            writer.writerows(users_created)

    return {
        "users_created": len(users_created),
        "users_skipped": users_skipped,
        "subsystems_created": len(sub_created),
        "subsystems_skipped": sub_skipped,
        "subsystems_secrets": sub_created,
        "shortcuts_created": sc_created,
        "shortcuts_skipped": sc_skipped,
        "credentials_file": str(credentials_out) if credentials_out else "",
    }


def main() -> None:
    for stream in (sys.stdout, sys.stderr):
        if stream is not None and hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="Import legacy lnwork_open data into lnwork_cas")
    parser.add_argument("--config", "-c", default="config.local.yml", help="lnwork_cas config file")
    parser.add_argument("--input", "-i", default="data/legacy_export.json", help="Exported legacy JSON file")
    parser.add_argument("--ttl-hours", type=int, default=168, help="Dynamic temp password TTL in hours (1-168)")
    parser.add_argument(
        "--credentials-out",
        default="data/migrated_user_passwords.csv",
        help="CSV output path for generated one-time user temporary passwords",
    )
    args = parser.parse_args()

    result = run_import(
        Path(args.input).resolve(),
        config_path=args.config,
        temp_password_ttl_hours=args.ttl_hours,
        credentials_out=Path(args.credentials_out).resolve(),
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

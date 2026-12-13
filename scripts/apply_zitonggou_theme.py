# -*- coding: utf-8 -*-
"""Bind downloaded Zitonggou local icons & backgrounds into the CAS database and enable the zitonggou theme."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from sqlalchemy import select

from lnwork_cas.config import conf
from lnwork_cas.db.base import utc_now
from lnwork_cas.db.database import Database
from lnwork_cas.db.models import Subsystem, SubsystemShortcut, SystemConfig

SUBSYSTEM_ICONS = {
    "eng-cockpit": "sub-eng-cockpit.png",
    "eng-manage": "sub-eng-manage.png",
    "dispatch-ops": "sub-dispatch-ops.png",
    "ai-assistant": "sub-ai-assistant.png",
}

MINIO_ID_TO_ICON = {
    "sys/72e55af00a7baa2980cc43abbb2bc607.png": "sub-eng-cockpit.png",
    "sys/bc5784f863eec84e4e3e22ca44218eef.png": "sub-eng-manage.png",
    "sys/4899b13d6727e649733ed50ffff5021d.png": "sub-dispatch-ops.png",
    "sys/492492948bbc35d29dd17b6011123e8c.ico": "sub-ai-assistant.ico",
    "sys/bac8517625fd8676ddb0144b270cc4eb.png": "sc-project.png",
    "sys/dfdc08029fc805aa1a4adc35cff8c065.png": "sc-cockpit.png",
    "sys/52d24ab82abfe765991ebcf2864f7a40.png": "sc-bim.png",
    "sys/5ec9e62f189f6b5d98a3a0ec0fb35fb7.png": "sc-video-eng.png",
    "sys/1dc96a8ce438ba338bc5422dbe80180b.png": "sc-disaster.png",
    "sys/fd497e02183508c1cbd8ae102a381e71.png": "sc-immigration.png",
    "sys/864f9871baf234868109f5996aaced39.png": "sc-system.png",
    "sys/98113971b5c7e3d9b709defc07bcb569.png": "sc-irrigation-intro.png",
    "sys/e9dab62e2a1fc40aa9278ee7ebe0ce37.png": "sc-onemap.png",
    "sys/b0ed367c57465d6284acc8165a913fcb.png": "sc-flood.png",
    "sys/0479b1da8dce2852a5fdf0a28e56d58c.png": "sc-dam-safety.png",
    "sys/6d8affa9bb284474eea6b02ee7cc8272.png": "sc-inspection.png",
    "sys/59030fd89c8f82b2e9bf4f6a8b47e91f.png": "sc-water-usage.png",
    "sys/b1c34c0af0ba64aa4838eedfb87d2345.png": "sc-water-quality.png",
    "sys/ac5004bba55d6a992bff764466caaef0.png": "sc-gate-control.png",
}

SHORTCUT_FALLBACK_ICONS = {
    ("eng-manage", "项目建设管理"): "sc-project.png",
    ("eng-manage", "驾驶舱"): "sc-cockpit.png",
    ("eng-manage", "BIM应用管理"): "sc-bim.png",
    ("eng-manage", "大坝碾压"): "sc-dam-rolling.png",
    ("eng-manage", "视频监控"): "sc-video-eng.png",
    ("eng-manage", "灾害预警"): "sc-disaster.png",
    ("eng-manage", "移民管理"): "sc-immigration.png",
    ("eng-manage", "系统管理"): "sc-system.png",
    ("dispatch-ops", "灌区简介"): "sc-irrigation-intro.png",
    ("dispatch-ops", "一张图"): "sc-onemap.png",
    ("dispatch-ops", "防汛管理"): "sc-flood.png",
    ("dispatch-ops", "大坝安全"): "sc-dam-safety.png",
    ("dispatch-ops", "工程巡检"): "sc-inspection.png",
    ("dispatch-ops", "用水管理"): "sc-water-usage.png",
    ("dispatch-ops", "水质管理"): "sc-water-quality.png",
    ("dispatch-ops", "闸门控制"): "sc-gate-control.png",
    ("dispatch-ops", "视频监控"): "sc-video-ops.png",
}


def _upsert_config(session, key: str, value: str, category: str = "branding") -> None:
    row = session.get(SystemConfig, key)
    now = utc_now()
    if row is None:
        session.add(
            SystemConfig(
                config_key=key,
                config_value=value,
                category=category,
                updated_by="zitonggou-setup",
                updated_at=now,
            )
        )
    else:
        row.config_value = value
        row.updated_by = "zitonggou-setup"
        row.updated_at = now


def _resolve_local_icon(current_url: str, fallback: str = "") -> str:
    url = (current_url or "").strip()
    for minio_id, local_name in MINIO_ID_TO_ICON.items():
        if minio_id in url:
            return local_name
    return fallback or url


def main() -> None:
    for stream in (sys.stdout, sys.stderr):
        if stream is not None and hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="Apply Zitonggou Reservoir theme & local asset filenames to CAS DB.")
    parser.add_argument("--config", required=True, help="Path to config.yml")
    args = parser.parse_args()

    conf.initialize(str(Path(args.config).resolve()))
    db = Database(conf.database_url, echo=False, ensure_admin=False)

    updated_subsystems = 0
    updated_shortcuts = 0

    with db.session() as s:
        subs = s.execute(select(Subsystem)).scalars().all()
        sub_code_by_id = {sub.id: sub.app_code for sub in subs}

        for sub in subs:
            target_icon = SUBSYSTEM_ICONS.get(sub.app_code) or _resolve_local_icon(sub.icon_url)
            if target_icon and sub.icon_url != target_icon:
                sub.icon_url = target_icon
                updated_subsystems += 1

        shortcuts = s.execute(select(SubsystemShortcut)).scalars().all()
        for sc in shortcuts:
            sub_code = sub_code_by_id.get(sc.subsystem_id, "")
            explicit = SHORTCUT_FALLBACK_ICONS.get((sub_code, sc.name), "")
            target_icon = explicit or _resolve_local_icon(sc.icon_url)
            if target_icon and sc.icon_url != target_icon:
                sc.icon_url = target_icon
                updated_shortcuts += 1

        # Merge existing theme_backgrounds so dark-tech / light-enterprise custom configs are preserved
        existing_row = s.get(SystemConfig, "branding.theme_backgrounds")
        bgs: dict = {}
        if existing_row and existing_row.config_value:
            try:
                loaded = json.loads(existing_row.config_value)
                if isinstance(loaded, dict):
                    bgs = loaded
            except Exception:
                bgs = {}
        bgs.pop("water-classic", None)
        bgs["dark-tech"] = {
            "login_bg": "dark-tech-login-bg.jpg",
            "portal_bg": "dark-tech-portal-bg.jpg",
        }
        bgs["light-enterprise"] = {
            "login_bg": "light-enterprise-login-bg.jpg",
            "portal_bg": "light-enterprise-portal-bg.jpg",
        }
        bgs["zitonggou"] = {
            "login_bg": "zitonggou-login-bg.png",
            "portal_bg": "zitonggou-portal-video.mp4",
        }

        _upsert_config(s, "branding.portal_theme", "zitonggou")
        _upsert_config(s, "branding.theme_backgrounds", json.dumps(bgs, ensure_ascii=False))
        _upsert_config(s, "branding.site_title", "梓桐沟水库管理中心")
        _upsert_config(s, "branding.portal_title", "遂宁市梓桐沟水库全生命周期管理平台")
        _upsert_config(s, "branding.copyright", "遂宁市船山区水利局")
        _upsert_config(s, "branding.support_text", "联通（四川）产业互联网有限公司")

    print(
        json.dumps(
            {
                "active_theme": "zitonggou",
                "updated_subsystems": updated_subsystems,
                "updated_shortcuts": updated_shortcuts,
                "zitonggou_backgrounds": {
                    "login_bg": "zitonggou-login-bg.png",
                    "portal_bg": "zitonggou-portal-video.mp4",
                },
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()

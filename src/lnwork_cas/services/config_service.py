# -*- coding: utf-8 -*-
"""Runtime security policy and branding configuration service (DB overrides config.yml)."""

from __future__ import annotations

import json
from typing import Any, Dict, List

from sqlalchemy import select
from sqlalchemy.orm import Session

from lnwork_cas.config import conf
from lnwork_cas.db.base import utc_now
from lnwork_cas.db.database import Database
from lnwork_cas.db.models import SystemConfig
from lnwork_cas.security.sm2 import public_key_for_frontend
from lnwork_cas.services.asset_service import (
    detect_media_type,
    resolve_asset_url,
    validate_asset_reference,
)
from lnwork_cas.services.audit_service import record_audit_in_session
from lnwork_cas.services.errors import ServiceError

DEFAULT_THEME_ID = "dark-tech"

AVAILABLE_THEMES: List[Dict[str, Any]] = [
    {
        "id": "dark-tech",
        "name": "深蓝科技风",
        "description": "深色专业认证风格，左右分栏登录页与现代卡片门户，适合通用数字化平台。",
        "mode": "dark",
        "preview": {"bg": "#0b1020", "surface": "#111827", "accent": "#2563eb", "text": "#e5e7eb"},
    },
    {
        "id": "zitonggou",
        "name": "梓桐沟水库主题",
        "description": "遂宁市梓桐沟水库全生命周期平台专属风格：顶部徽标栏与玻璃拟态登录框，门户全屏航拍实景视频、水波纹大卡片、底部快捷栏与背景显隐开关。",
        "mode": "dark",
        "preview": {"bg": "#082032", "surface": "#366b8a", "accent": "#3c81ff", "text": "#b7eeff"},
    },
    {
        "id": "light-enterprise",
        "name": "政企清爽浅色风",
        "description": "明亮简洁的浅色办公风格，高对比度卡片与清晰层级，适合常规政企 OA/ERP 系统。",
        "mode": "light",
        "preview": {"bg": "#f1f5f9", "surface": "#ffffff", "accent": "#2563eb", "text": "#0f172a"},
    },
]

VALID_THEME_IDS = {t["id"] for t in AVAILABLE_THEMES}
THEME_ALIASES = {"water-classic": "zitonggou"}

SECURITY_INT_RULES: Dict[str, tuple[int, int, str]] = {
    "password_min_length": (8, 64, "密码最短长度须在 8–64 之间"),
    "password_max_length": (16, 128, "密码最长长度须在 16–128 之间"),
    "password_max_age_days": (0, 3650, "密码有效期须在 0–3650 天之间（0 表示永不过期）"),
    "password_warn_days": (0, 365, "密码临期提醒须在 0–365 天之间"),
    "password_history_count": (0, 20, "历史密码不可重复次数须在 0–20 之间"),
    "temp_password_length": (10, 24, "动态临时密码长度须在 10–24 之间"),
    "temp_password_ttl_hours": (1, 168, "动态临时密码有效期须在 1–168 小时之间"),
    "captcha_threshold": (1, 20, "触发验证码失败次数须在 1–20 之间"),
    "lockout_threshold": (1, 20, "锁定账号失败次数须在 1–20 之间"),
    "lockout_duration_minutes": (1, 1440, "账号锁定时长须在 1–1440 分钟之间"),
    "rate_limit_login_per_minute": (1, 1000, "登录接口单 IP 每分钟限流须在 1–1000 之间"),
    "rate_limit_captcha_per_minute": (1, 1000, "验证码接口单 IP 每分钟限流须在 1–1000 之间"),
    "rate_limit_change_password_per_minute": (1, 1000, "改密接口单 IP 每分钟限流须在 1–1000 之间"),
    "rate_limit_authorized_per_minute": (1, 10000, "子系统授权校验单 IP 每分钟限流须在 1–10000 之间"),
}

CAS_INT_RULES: Dict[str, tuple[int, int, str]] = {
    "sso_session_ttl": (300, 30 * 86400, "普通登录 SSO 会话有效期须在 5 分钟至 30 天之间"),
    "sso_remember_ttl": (300, 30 * 86400, "记住登录 SSO 会话有效期须在 5 分钟至 30 天之间"),
    "service_ticket_ttl": (30, 600, "单次 CAS 服务票据 (ST) 有效期须在 30–600 秒之间"),
    "password_change_token_ttl": (300, 7200, "强制改密临时令牌有效期须在 5–120 分钟之间"),
}

BRANDING_KEYS = {
    "site_title": ("brand_site_title", 128),
    "portal_title": ("brand_portal_title", 128),
    "copyright": ("brand_copyright", 200),
    "support_text": ("brand_support_text", 200),
    "login_tips": ("brand_login_tips", 1000),
    "logo_url": ("", 512),
    "login_bg_url": ("", 512),
}


def _load_db_configs(session: Session) -> Dict[str, str]:
    rows = session.execute(select(SystemConfig)).scalars().all()
    return {row.config_key: row.config_value for row in rows}


def get_security_policy_in_session(session: Session) -> Dict[str, int]:
    overrides = _load_db_configs(session)
    policy: Dict[str, int] = {}
    for key in SECURITY_INT_RULES:
        default_val = int(getattr(conf, key))
        raw = overrides.get(f"security.{key}")
        if raw is not None and raw != "":
            try:
                policy[key] = int(raw)
                continue
            except ValueError:
                pass
        policy[key] = default_val
    return policy


def get_security_policy(db: Database) -> Dict[str, int]:
    with db.read_session() as s:
        return get_security_policy_in_session(s)


def get_cas_policy_in_session(session: Session) -> Dict[str, int]:
    overrides = _load_db_configs(session)
    policy: Dict[str, int] = {}
    for key in CAS_INT_RULES:
        default_val = int(getattr(conf, key))
        raw = overrides.get(f"cas.{key}")
        if raw is not None and raw != "":
            try:
                policy[key] = int(raw)
                continue
            except ValueError:
                pass
        policy[key] = default_val
    return policy


def get_cas_policy(db: Database) -> Dict[str, int]:
    with db.read_session() as s:
        return get_cas_policy_in_session(s)


def get_branding_in_session(session: Session) -> Dict[str, str]:
    overrides = _load_db_configs(session)
    result: Dict[str, str] = {}
    for key, (conf_attr, _max_len) in BRANDING_KEYS.items():
        default_val = str(getattr(conf, conf_attr, "")) if conf_attr else ""
        result[key] = overrides.get(f"branding.{key}", default_val)
    return result


def get_theme_config_in_session(session: Session) -> Dict[str, Any]:
    overrides = _load_db_configs(session)
    active = overrides.get("branding.portal_theme", DEFAULT_THEME_ID).strip()
    active = THEME_ALIASES.get(active, active)
    if active not in VALID_THEME_IDS:
        active = DEFAULT_THEME_ID

    raw_bgs = overrides.get("branding.theme_backgrounds", "")
    parsed_bgs: Dict[str, Any] = {}
    if raw_bgs:
        try:
            loaded = json.loads(raw_bgs)
            if isinstance(loaded, dict):
                parsed_bgs = loaded
        except Exception:
            parsed_bgs = {}

    backgrounds: Dict[str, Dict[str, str]] = {}
    for t in AVAILABLE_THEMES:
        tid = t["id"]
        entry = parsed_bgs.get(tid) if isinstance(parsed_bgs.get(tid), dict) else {}
        if not entry and tid == "zitonggou" and isinstance(parsed_bgs.get("water-classic"), dict):
            entry = parsed_bgs["water-classic"]
        login_bg = str(entry.get("login_bg") or "").strip()
        portal_bg = str(entry.get("portal_bg") or "").strip()
        # Backwards-compatible fallback to legacy branding.login_bg_url on default theme
        if not login_bg and tid == DEFAULT_THEME_ID:
            login_bg = overrides.get("branding.login_bg_url", "").strip()
        backgrounds[tid] = {"login_bg": login_bg, "portal_bg": portal_bg}

    active_bgs = backgrounds.get(active, {"login_bg": "", "portal_bg": ""})
    login_bg_url = resolve_asset_url(active_bgs["login_bg"], "backgrounds")
    portal_bg_url = resolve_asset_url(active_bgs["portal_bg"], "backgrounds")

    return {
        "active_theme": active,
        "backgrounds": backgrounds,
        "login_bg": active_bgs["login_bg"],
        "login_bg_url": login_bg_url,
        "login_bg_type": detect_media_type(login_bg_url),
        "portal_bg": active_bgs["portal_bg"],
        "portal_bg_url": portal_bg_url,
        "portal_bg_type": detect_media_type(portal_bg_url),
        "available_themes": AVAILABLE_THEMES,
    }


def get_all_settings(db: Database) -> Dict[str, Any]:
    with db.read_session() as s:
        cas_policy = get_cas_policy_in_session(s)
        theme_cfg = get_theme_config_in_session(s)
        return {
            "security": get_security_policy_in_session(s),
            "branding": get_branding_in_session(s),
            "theme": theme_cfg,
            "assets": {
                "dir": conf.assets_dir,
                "url_prefix": conf.assets_url_prefix,
            },
            "cas": {
                **cas_policy,
                "sm2_enabled": conf.sm2_enabled,
            },
        }


def get_public_config(db: Database) -> Dict[str, Any]:
    with db.read_session() as s:
        policy = get_security_policy_in_session(s)
        branding = get_branding_in_session(s)
        cas_policy = get_cas_policy_in_session(s)
        theme_cfg = get_theme_config_in_session(s)
    sm2_pub = public_key_for_frontend(conf.sm2_public_key) if conf.sm2_enabled and conf.sm2_public_key else ""
    return {
        "branding": branding,
        "theme": {
            "active_theme": theme_cfg["active_theme"],
            "login_bg_url": theme_cfg["login_bg_url"],
            "login_bg_type": theme_cfg["login_bg_type"],
            "portal_bg_url": theme_cfg["portal_bg_url"],
            "portal_bg_type": theme_cfg["portal_bg_type"],
        },
        "sm2": {
            "enabled": bool(conf.sm2_enabled and sm2_pub),
            "public_key": sm2_pub,
            "cipher_mode": 1,
        },
        "cas": {
            "sso_session_ttl": cas_policy["sso_session_ttl"],
            "sso_remember_ttl": cas_policy["sso_remember_ttl"],
        },
        "password_policy": {
            "min_length": policy["password_min_length"],
            "max_length": policy["password_max_length"],
            "max_age_days": policy["password_max_age_days"],
            "warn_days": policy["password_warn_days"],
            "history_count": policy["password_history_count"],
        },
    }


def update_settings(
    db: Database,
    payload: Dict[str, Any],
    *,
    actor_user_id: str,
    actor_username: str,
    client_ip: str = "",
    user_agent: str = "",
) -> Dict[str, Any]:
    if not isinstance(payload, dict):
        raise ServiceError("请求参数必须为对象")

    with db.session() as s:
        current_sec = get_security_policy_in_session(s)
        changed: Dict[str, Any] = {}

        sec_patch = payload.get("security")
        if isinstance(sec_patch, dict):
            next_sec = dict(current_sec)
            for key, (low, high, msg) in SECURITY_INT_RULES.items():
                if key not in sec_patch:
                    continue
                val = sec_patch[key]
                if isinstance(val, bool) or not isinstance(val, int) or not low <= val <= high:
                    raise ServiceError(msg)
                next_sec[key] = val

            if next_sec["password_min_length"] > next_sec["password_max_length"]:
                raise ServiceError("密码最短长度不能大于最长长度")
            if next_sec["captcha_threshold"] > next_sec["lockout_threshold"]:
                raise ServiceError("触发验证码失败次数不能大于账号锁定阈值")

            for key, val in next_sec.items():
                if val != current_sec.get(key):
                    _upsert_config(s, f"security.{key}", str(val), "security", actor_username)
                    changed[f"security.{key}"] = val

        cas_patch = payload.get("cas")
        if isinstance(cas_patch, dict):
            current_cas = get_cas_policy_in_session(s)
            next_cas = dict(current_cas)
            for key, (low, high, msg) in CAS_INT_RULES.items():
                if key not in cas_patch:
                    continue
                val = cas_patch[key]
                if isinstance(val, bool) or not isinstance(val, int) or not low <= val <= high:
                    raise ServiceError(msg)
                next_cas[key] = val

            if next_cas["sso_remember_ttl"] < next_cas["sso_session_ttl"]:
                raise ServiceError("记住登录会话有效期不能小于普通登录会话有效期")

            for key, val in next_cas.items():
                if val != current_cas.get(key):
                    _upsert_config(s, f"cas.{key}", str(val), "cas", actor_username)
                    changed[f"cas.{key}"] = val

        brand_patch = payload.get("branding")
        if isinstance(brand_patch, dict):
            for key, (_conf_attr, max_len) in BRANDING_KEYS.items():
                if key not in brand_patch:
                    continue
                raw = brand_patch[key]
                if not isinstance(raw, str):
                    raise ServiceError(f"branding.{key} 必须为字符串")
                val = raw.strip()
                if len(val) > max_len:
                    raise ServiceError(f"branding.{key} 长度不能超过 {max_len} 个字符")
                if key in {"logo_url", "login_bg_url"} and val:
                    lower = val.lower()
                    if not (lower.startswith("http://") or lower.startswith("https://") or lower.startswith("/")):
                        raise ServiceError(f"branding.{key} 必须为合法的 http(s) 或站内路径")
                _upsert_config(s, f"branding.{key}", val, "branding", actor_username)
                changed[f"branding.{key}"] = val

        theme_patch = payload.get("theme")
        if isinstance(theme_patch, dict):
            current_theme = get_theme_config_in_session(s)
            if "active_theme" in theme_patch:
                next_theme = str(theme_patch.get("active_theme") or "").strip()
                if next_theme not in VALID_THEME_IDS:
                    raise ServiceError("不支持的主题标识")
                if next_theme != current_theme["active_theme"]:
                    _upsert_config(s, "branding.portal_theme", next_theme, "branding", actor_username)
                    changed["branding.portal_theme"] = next_theme

            if "backgrounds" in theme_patch:
                bg_patch = theme_patch.get("backgrounds")
                if not isinstance(bg_patch, dict):
                    raise ServiceError("theme.backgrounds 必须为对象")
                merged_bgs = {
                    tid: dict(vals) for tid, vals in current_theme["backgrounds"].items()
                }
                for tid, entry in bg_patch.items():
                    if tid not in VALID_THEME_IDS:
                        raise ServiceError(f"未知的主题标识：{tid}")
                    if not isinstance(entry, dict):
                        raise ServiceError(f"主题 {tid} 背景配置必须为对象")
                    if "login_bg" in entry:
                        merged_bgs[tid]["login_bg"] = validate_asset_reference(
                            str(entry.get("login_bg") or ""), "backgrounds", field_label="登录页背景"
                        )
                    if "portal_bg" in entry:
                        merged_bgs[tid]["portal_bg"] = validate_asset_reference(
                            str(entry.get("portal_bg") or ""), "backgrounds", field_label="门户页背景"
                        )
                _upsert_config(
                    s,
                    "branding.theme_backgrounds",
                    json.dumps(merged_bgs, ensure_ascii=False),
                    "branding",
                    actor_username,
                )
                changed["branding.theme_backgrounds"] = True

        if changed:
            record_audit_in_session(
                s,
                action="settings.update",
                actor_user_id=actor_user_id,
                actor_username=actor_username,
                target_type="system_config",
                target_id="global",
                status="success",
                client_ip=client_ip,
                user_agent=user_agent,
                detail={"changed_keys": sorted(changed.keys())},
            )

    return get_all_settings(db)


def _upsert_config(session: Session, key: str, value: str, category: str, actor: str) -> None:
    row = session.get(SystemConfig, key)
    now = utc_now()
    if row is None:
        session.add(
            SystemConfig(
                config_key=key,
                config_value=value,
                category=category,
                updated_by=actor,
                updated_at=now,
            )
        )
    else:
        row.config_value = value
        row.updated_by = actor
        row.updated_at = now

# -*- coding: utf-8 -*-
"""Configuration loader and validator for lnwork_cas."""

from __future__ import annotations

import logging
import os
import sys
from pathlib import Path
from typing import Any, List, Optional, Type, TypeVar

from yaml import YAMLError
from yaml import safe_load as yaml_load

logger = logging.getLogger("lnwork_cas")

DEFAULT_CONFIG_NAME = "config.yml"
ENV_HOME_VAR = "LNWORK_CAS_HOME"
PROGRAM_DIR = Path(__file__).parent.resolve()

T = TypeVar("T", bound="AppConfig")


def resolve_config_path(config_file: Optional[str] = None) -> Path:
    if config_file:
        return Path(config_file).resolve()
    if os.environ.get(ENV_HOME_VAR):
        return (Path(os.environ[ENV_HOME_VAR]) / DEFAULT_CONFIG_NAME).resolve()
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent / DEFAULT_CONFIG_NAME
    local = Path.cwd() / "config.local.yml"
    default = Path.cwd() / DEFAULT_CONFIG_NAME
    return local if local.exists() else default if default.exists() else PROGRAM_DIR / DEFAULT_CONFIG_NAME


class ConfigError(Exception):
    pass


class ConfigValidationError(ConfigError):
    pass


def _env_bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None or raw == "":
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


class AppConfig:
    _instance: Optional["AppConfig"] = None
    _initialized: bool = False

    # Defaults so attributes always exist even before initialize()
    app_name: str = "lnwork_cas"
    app_title: str = "领数云统一身份认证中心"
    web_host: str = "0.0.0.0"
    web_port: int = 8443
    cookie_secure: bool = False
    trusted_proxy_hops: int = 1
    cors_allowed_origins: List[str] = []

    database_url: str = "sqlite:///data/lnwork_cas.db"
    db_pool_size: int = 15
    db_max_overflow: int = 10
    db_pool_recycle: int = 1800
    db_pool_timeout: int = 10
    db_echo: bool = False

    session_secret: str = ""
    admin_username: str = "admin"
    admin_password: str = ""
    admin_must_change_password: bool = False

    sm2_enabled: bool = True
    sm2_private_key: str = ""
    sm2_public_key: str = ""

    sso_session_ttl: int = 86400
    sso_remember_ttl: int = 604800
    service_ticket_ttl: int = 120
    password_change_token_ttl: int = 900
    slo_timeout: float = 3.0
    cleanup_interval: int = 60

    password_min_length: int = 8
    password_max_length: int = 64
    password_max_age_days: int = 90
    password_warn_days: int = 14
    password_history_count: int = 5
    temp_password_length: int = 12
    temp_password_ttl_hours: int = 24
    captcha_threshold: int = 3
    captcha_ttl: int = 300
    lockout_threshold: int = 5
    lockout_duration_minutes: int = 30
    ip_rate_limit_max_failures: int = 30
    rate_limit_login_per_minute: int = 10
    rate_limit_captcha_per_minute: int = 20
    rate_limit_change_password_per_minute: int = 10
    rate_limit_authorized_per_minute: int = 60

    brand_site_title: str = "领数云统一身份认证"
    brand_portal_title: str = "领数云开放平台"
    brand_copyright: str = "成都领数云科技有限公司"
    brand_support_text: str = ""
    brand_login_tips: str = ""

    assets_dir: str = "data/assets"
    assets_url_prefix: str = "/assets"

    def __new__(cls: Type[T], *args: Any, **kwargs: Any) -> T:
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._config_data = {}
            cls._instance._config_path = None
        return cls._instance

    def reset_for_tests(self) -> None:
        self.__class__._initialized = False
        self._config_data = {}
        self._config_path = None

    def initialize(self, config_file: Optional[str] = None, *, force: bool = False) -> None:
        if self.__class__._initialized and not force:
            logger.warning("Configuration has already been initialized")
            return
        try:
            self._config_path = resolve_config_path(config_file)
            self._load_config()
            self._parse_config()
            self._validate_config()
            self.__class__._initialized = True
            logger.info("Configuration initialized from %s", self._config_path)
        except ConfigError:
            raise
        except Exception as exc:
            logger.critical("Configuration initialization failed: %s", exc)
            raise ConfigError(f"Configuration loading failed: {exc}") from exc

    def _load_config(self) -> None:
        try:
            with open(self._config_path, "r", encoding="utf-8") as f:
                self._config_data = yaml_load(f) or {}
        except FileNotFoundError as exc:
            raise ConfigError(f"Configuration file does not exist: {self._config_path}") from exc
        except YAMLError as exc:
            raise ConfigError(f"YAML parse error: {exc}") from exc

    def _parse_config(self) -> None:
        app_conf = self._config_data.get("app", {}) or {}
        self.app_name = str(app_conf.get("name", "lnwork_cas"))
        self.app_title = str(app_conf.get("title", "领数云统一身份认证中心"))

        server_conf = self._config_data.get("server", {}) or {}
        self.web_host = os.environ.get("LNWORK_CAS_HOST", str(server_conf.get("host", "0.0.0.0")))
        self.web_port = int(os.environ.get("LNWORK_CAS_PORT", str(server_conf.get("web_port", 8443))))
        self.cookie_secure = _env_bool("LNWORK_CAS_COOKIE_SECURE", bool(server_conf.get("cookie_secure", False)))
        self.trusted_proxy_hops = int(server_conf.get("trusted_proxy_hops", 1))
        origins = server_conf.get("cors_allowed_origins", []) or []
        if not isinstance(origins, list):
            raise ConfigValidationError("server.cors_allowed_origins must be a list")
        self.cors_allowed_origins = [str(o).strip().rstrip("/") for o in origins if str(o).strip()]

        db_conf = self._config_data.get("database", {}) or {}
        self.database_url = os.environ.get(
            "LNWORK_CAS_DATABASE_URL",
            str(db_conf.get("url", "sqlite:///data/lnwork_cas.db")),
        )
        self.db_pool_size = int(db_conf.get("pool_size", 15))
        self.db_max_overflow = int(db_conf.get("max_overflow", 10))
        self.db_pool_recycle = int(db_conf.get("pool_recycle", 1800))
        self.db_pool_timeout = int(db_conf.get("pool_timeout", 10))
        self.db_echo = bool(db_conf.get("echo", False))

        auth_conf = self._config_data.get("auth", {}) or {}
        self.session_secret = os.environ.get("LNWORK_CAS_SESSION_SECRET", str(auth_conf.get("session_secret", "")))
        self.admin_username = str(auth_conf.get("admin_username", "admin")).strip().lower()
        self.admin_password = os.environ.get("LNWORK_CAS_ADMIN_PASSWORD", str(auth_conf.get("admin_password", "")))
        self.admin_must_change_password = bool(auth_conf.get("admin_must_change_password", False))

        sm2_conf = self._config_data.get("sm2", {}) or {}
        self.sm2_enabled = _env_bool("LNWORK_CAS_SM2_ENABLED", bool(sm2_conf.get("enabled", True)))
        self.sm2_private_key = os.environ.get(
            "LNWORK_CAS_SM2_PRIVATE_KEY",
            str(sm2_conf.get("private_key", "")),
        ).strip()
        self.sm2_public_key = os.environ.get(
            "LNWORK_CAS_SM2_PUBLIC_KEY",
            str(sm2_conf.get("public_key", "")),
        ).strip()
        if self.sm2_public_key.lower().startswith("04") and len(self.sm2_public_key) == 130:
            self.sm2_public_key = self.sm2_public_key[2:]

        cas_conf = self._config_data.get("cas", {}) or {}
        self.sso_session_ttl = int(cas_conf.get("sso_session_ttl", 86400))
        self.sso_remember_ttl = int(cas_conf.get("sso_remember_ttl", 604800))
        self.service_ticket_ttl = int(cas_conf.get("service_ticket_ttl", 120))
        self.password_change_token_ttl = int(cas_conf.get("password_change_token_ttl", 900))
        self.slo_timeout = float(cas_conf.get("slo_timeout", 3.0))
        self.cleanup_interval = int(cas_conf.get("cleanup_interval", 60))

        sec_conf = self._config_data.get("security", {}) or {}
        self.password_min_length = int(sec_conf.get("password_min_length", 8))
        self.password_max_length = int(sec_conf.get("password_max_length", 64))
        self.password_max_age_days = int(sec_conf.get("password_max_age_days", 90))
        self.password_warn_days = int(sec_conf.get("password_warn_days", 14))
        self.password_history_count = int(sec_conf.get("password_history_count", 5))
        self.temp_password_length = int(sec_conf.get("temp_password_length", 12))
        self.temp_password_ttl_hours = int(sec_conf.get("temp_password_ttl_hours", 24))
        self.captcha_threshold = int(sec_conf.get("captcha_threshold", 3))
        self.captcha_ttl = int(sec_conf.get("captcha_ttl", 300))
        self.lockout_threshold = int(sec_conf.get("lockout_threshold", 5))
        self.lockout_duration_minutes = int(sec_conf.get("lockout_duration_minutes", 30))
        self.ip_rate_limit_max_failures = int(sec_conf.get("ip_rate_limit_max_failures", 30))
        self.rate_limit_login_per_minute = int(sec_conf.get("rate_limit_login_per_minute", 10))
        self.rate_limit_captcha_per_minute = int(sec_conf.get("rate_limit_captcha_per_minute", 20))
        self.rate_limit_change_password_per_minute = int(sec_conf.get("rate_limit_change_password_per_minute", 10))
        self.rate_limit_authorized_per_minute = int(sec_conf.get("rate_limit_authorized_per_minute", 60))

        brand_conf = self._config_data.get("branding", {}) or {}
        self.brand_site_title = str(brand_conf.get("site_title", "领数云统一身份认证"))
        self.brand_portal_title = str(brand_conf.get("portal_title", "领数云开放平台"))
        self.brand_copyright = str(brand_conf.get("copyright", "成都领数云科技有限公司"))
        self.brand_support_text = str(brand_conf.get("support_text", ""))
        self.brand_login_tips = str(
            brand_conf.get(
                "login_tips",
                "1、用户名不区分大小写；2、首次登录或密码过期后须立即修改密码；3、忘记密码请联系系统管理员重置动态临时密码。",
            )
        )

        assets_conf = self._config_data.get("assets", {}) or {}
        raw_assets_dir = os.environ.get("LNWORK_CAS_ASSETS_DIR", str(assets_conf.get("dir", "data/assets"))).strip()
        self.assets_dir = raw_assets_dir or "data/assets"
        raw_prefix = os.environ.get(
            "LNWORK_CAS_ASSETS_URL_PREFIX", str(assets_conf.get("url_prefix", "/assets"))
        ).strip()
        self.assets_url_prefix = "/" + raw_prefix.strip("/") if raw_prefix else "/assets"

    def _validate_config(self) -> None:
        if not 1 <= self.web_port <= 65535:
            raise ConfigValidationError("server.web_port 必须为 1–65535 的整数")
        if self.trusted_proxy_hops < 0 or self.trusted_proxy_hops > 10:
            raise ConfigValidationError("server.trusted_proxy_hops 必须为 0–10 的整数")
        if len(self.session_secret.encode("utf-8")) < 32:
            raise ConfigValidationError("auth.session_secret 至少需要 32 字节")
        if not self.admin_username:
            raise ConfigValidationError("auth.admin_username 不能为空")
        if not self.database_url.strip():
            raise ConfigValidationError("database.url 不能为空")
        if self.sm2_enabled:
            if len(self.sm2_private_key) != 64 or len(self.sm2_public_key) != 128:
                raise ConfigValidationError(
                    "启用 SM2 加密时必须配置有效的 sm2.private_key (64 hex) 与 sm2.public_key (128 hex)"
                )
        if not 30 <= self.service_ticket_ttl <= 600:
            raise ConfigValidationError("cas.service_ticket_ttl 必须在 30–600 秒之间")
        if not 300 <= self.sso_session_ttl <= 30 * 86400:
            raise ConfigValidationError("cas.sso_session_ttl 必须在 300 秒至 30 天之间")
        if self.sso_remember_ttl < self.sso_session_ttl:
            raise ConfigValidationError("cas.sso_remember_ttl 不能小于 cas.sso_session_ttl")
        if not 8 <= self.password_min_length <= self.password_max_length <= 128:
            raise ConfigValidationError("密码长度范围无效（最小 8，最大 128）")
        if self.password_max_age_days < 0 or self.password_max_age_days > 3650:
            raise ConfigValidationError("security.password_max_age_days 必须为 0–3650")
        if self.password_warn_days < 0 or self.password_warn_days > 365:
            raise ConfigValidationError("security.password_warn_days 必须为 0–365")
        if not 10 <= self.temp_password_length <= 24:
            raise ConfigValidationError("security.temp_password_length 必须在 10–24 之间")
        if not 1 <= self.temp_password_ttl_hours <= 168:
            raise ConfigValidationError("security.temp_password_ttl_hours 必须在 1–168 小时之间")
        if not 1 <= self.captcha_threshold <= self.lockout_threshold <= 20:
            raise ConfigValidationError("验证码阈值与锁定阈值配置无效")
        if not 1 <= self.lockout_duration_minutes <= 1440:
            raise ConfigValidationError("security.lockout_duration_minutes 必须在 1–1440 分钟之间")
        for rl_key in (
            "rate_limit_login_per_minute",
            "rate_limit_captcha_per_minute",
            "rate_limit_change_password_per_minute",
            "rate_limit_authorized_per_minute",
        ):
            val = getattr(self, rl_key)
            if not 1 <= val <= 10000:
                raise ConfigValidationError(f"security.{rl_key} 必须在 1–10000 之间")

        self.database_url = self._resolve_sqlite_url(self.database_url)
        self.assets_dir = self._resolve_assets_dir(self.assets_dir)

    @staticmethod
    def _resolve_assets_dir(raw: str) -> str:
        path = Path(raw)
        if not path.is_absolute():
            path = (Path.cwd() / path).resolve()
        (path / "backgrounds").mkdir(parents=True, exist_ok=True)
        (path / "icons").mkdir(parents=True, exist_ok=True)
        return str(path)

    @staticmethod
    def _resolve_sqlite_url(url: str) -> str:
        if not url.startswith("sqlite:///"):
            return url
        raw = url[len("sqlite:///") :]
        if raw in {":memory:", ""} or raw.startswith("/"):
            return url
        path = Path(raw)
        if not path.is_absolute():
            path = (Path.cwd() / path).resolve()
        path.parent.mkdir(parents=True, exist_ok=True)
        return f"sqlite:///{path.as_posix()}"

    @property
    def config_path(self) -> Optional[Path]:
        return self._config_path


conf = AppConfig()

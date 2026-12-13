# -*- coding: utf-8 -*-
"""CLI entrypoint for lnwork_cas."""

from __future__ import annotations

import argparse
import json
import logging.config
import os
import secrets
import sys
from pathlib import Path

DEFAULT_LOGGER_CONF = "logger.conf"
APP_TITLE = "领数云统一身份认证服务端 (CAS 3.0)"
PROGRAM_DIR = Path(__file__).parent.resolve()


def main() -> None:
    for stream in (sys.stdout, sys.stderr):
        if stream is not None and hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description=APP_TITLE)
    parser.add_argument("--config", "-c", type=str, default=None, help="配置文件路径")
    parser.add_argument("--logger-conf", type=str, default=None, help="日志配置文件路径")
    parser.add_argument("--init-config", metavar="PATH", help="生成部署配置模板（自动填入随机密钥），不覆盖已有文件")
    parser.add_argument("--generate-sm2-key", action="store_true", help="生成一对新的 SM2 国密公私钥并输出 JSON")

    from lnwork_cas import __version__

    parser.add_argument("--version", action="version", version=__version__)
    args = parser.parse_args()

    if args.generate_sm2_key:
        from lnwork_cas.security.sm2 import generate_sm2_keypair, public_key_for_frontend

        priv, pub = generate_sm2_keypair()
        print(
            json.dumps(
                {
                    "private_key": priv,
                    "public_key": pub,
                    "frontend_public_key": public_key_for_frontend(pub),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return

    if args.init_config:
        from lnwork_cas.security.sm2 import generate_sm2_keypair

        target = Path(args.init_config).resolve()
        target.parent.mkdir(parents=True, exist_ok=True)
        template = (PROGRAM_DIR / "config.yml").read_text(encoding="utf-8")
        priv, pub = generate_sm2_keypair()
        session_secret = secrets.token_hex(32)
        filled = (
            template.replace('session_secret: ""', f'session_secret: "{session_secret}"', 1)
            .replace('private_key: ""', f'private_key: "{priv}"', 1)
            .replace('public_key: ""', f'public_key: "{pub}"', 1)
        )
        with target.open("x", encoding="utf-8") as output:
            output.write(filled)
        print(str(target))
        return

    logger_conf_path = Path(args.logger_conf) if args.logger_conf else PROGRAM_DIR / DEFAULT_LOGGER_CONF
    if logger_conf_path.exists():
        logging.config.fileConfig(fname=str(logger_conf_path), disable_existing_loggers=False)
    else:
        logging.basicConfig(
            level=logging.INFO,
            format="%(levelname)s %(asctime)s %(name)s %(filename)s:%(lineno)d %(message)s",
        )

    if sys.platform == "win32":
        os.system(f"title {APP_TITLE}")

    from lnwork_cas.config import conf

    conf.initialize(args.config)

    from lnwork_cas.service import ServiceLauncher

    ServiceLauncher().configure_services()

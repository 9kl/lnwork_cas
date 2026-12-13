# -*- coding: utf-8 -*-
"""Initialize SQLAlchemy ORM schema and guard against missing columns."""

from __future__ import annotations

from sqlalchemy import Engine, inspect

from lnwork_cas.db.base import Base
import lnwork_cas.db.models  # noqa: F401 - register all ORM models on Base.metadata


def initialize_schema(engine: Engine) -> None:
    with engine.begin() as conn:
        inspector = inspect(conn)
        existing = set(inspector.get_table_names())
        missing = {
            name: sorted(set(table.c.keys()) - {col["name"] for col in inspector.get_columns(name)})
            for name, table in Base.metadata.tables.items()
            if name in existing
        }
        missing = {name: cols for name, cols in missing.items() if cols}
        if missing:
            raise RuntimeError(f"数据库结构与当前代码不一致，请先备份并迁移表结构：{missing}")
        Base.metadata.create_all(conn)

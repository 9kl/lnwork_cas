# -*- coding: utf-8 -*-
"""SQLAlchemy 2.0 ORM database facade (PostgreSQL primary, SQLite supported for tests)."""

from __future__ import annotations

import logging
from contextlib import contextmanager
from datetime import timedelta
from typing import Iterator, Optional

from sqlalchemy import create_engine, event, func, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from lnwork_cas.config import conf
from lnwork_cas.db.base import utc_now
from lnwork_cas.db.models import PasswordHistory, User
from lnwork_cas.db.schema import initialize_schema
from lnwork_cas.security.password import generate_dynamic_password, hash_password

logger = logging.getLogger("lnwork_cas")

_db: Optional["Database"] = None


class Database:
    def __init__(
        self,
        url: str,
        *,
        pool_size: int = 15,
        max_overflow: int = 10,
        pool_recycle: int = 1800,
        pool_timeout: int = 10,
        echo: bool = False,
        ensure_admin: bool = True,
    ) -> None:
        engine_kwargs: dict = {"future": True, "echo": echo}
        if url.startswith("sqlite"):
            engine_kwargs["connect_args"] = {"check_same_thread": False}
        else:
            engine_kwargs.update(
                {
                    "pool_pre_ping": True,
                    "pool_size": pool_size,
                    "max_overflow": max_overflow,
                    "pool_recycle": pool_recycle,
                    "pool_timeout": pool_timeout,
                }
            )

        self.engine: Engine = create_engine(url, **engine_kwargs)
        if self.engine.dialect.name == "sqlite":

            @event.listens_for(self.engine, "connect")
            def _sqlite_pragma(dbapi_conn, _connection_record):  # type: ignore[no-untyped-def]
                cursor = dbapi_conn.cursor()
                cursor.execute("PRAGMA foreign_keys=ON")
                cursor.close()

        self.SessionLocal = sessionmaker(
            bind=self.engine,
            class_=Session,
            autoflush=False,
            expire_on_commit=False,
        )
        initialize_schema(self.engine)
        self.generated_admin_password: Optional[str] = None
        if ensure_admin:
            self.ensure_default_admin()

    @contextmanager
    def session(self) -> Iterator[Session]:
        """Transactional ORM session (commits on success, rolls back on exception)."""
        db_session = self.SessionLocal()
        try:
            yield db_session
            db_session.commit()
        except Exception:
            db_session.rollback()
            raise
        finally:
            db_session.close()

    @contextmanager
    def read_session(self) -> Iterator[Session]:
        """Read-only ORM session."""
        db_session = self.SessionLocal()
        try:
            yield db_session
        finally:
            db_session.close()

    def ensure_default_admin(self) -> None:
        with self.session() as s:
            count = int(s.execute(select(func.count()).select_from(User)).scalar_one() or 0)
            if count > 0:
                return
            raw_pwd = conf.admin_password
            is_temp = False
            temp_expires = None
            must_change = conf.admin_must_change_password
            if not raw_pwd:
                raw_pwd = generate_dynamic_password(conf.temp_password_length)
                is_temp = True
                must_change = True
                temp_expires = utc_now() + timedelta(hours=conf.temp_password_ttl_hours)
                self.generated_admin_password = raw_pwd
                logger.warning(
                    "未配置初始管理员密码，已自动生成一次性临时密码：username=%s password=%s（%d小时内有效，首次登录须立即修改）",
                    conf.admin_username,
                    raw_pwd,
                    conf.temp_password_ttl_hours,
                )

            now = utc_now()
            pwd_hash = hash_password(raw_pwd)
            admin = User(
                username=conf.admin_username,
                display_name="系统超级管理员",
                password_hash=pwd_hash,
                is_super_admin=True,
                status="active",
                must_change_password=must_change,
                is_temp_password=is_temp,
                temp_password_expires_at=temp_expires,
                password_changed_at=now,
                password_never_expires=False,
            )
            s.add(admin)
            s.flush()
            s.add(PasswordHistory(user_id=admin.id, password_hash=pwd_hash, created_at=now))

    def dispose(self) -> None:
        self.engine.dispose()


def get_database() -> Database:
    global _db
    if _db is None:
        _db = Database(
            conf.database_url,
            pool_size=conf.db_pool_size,
            max_overflow=conf.db_max_overflow,
            pool_recycle=conf.db_pool_recycle,
            pool_timeout=conf.db_pool_timeout,
            echo=conf.db_echo,
        )
    return _db


def set_database_for_tests(db: Optional[Database]) -> None:
    global _db
    if _db is not None and _db is not db:
        _db.dispose()
    _db = db

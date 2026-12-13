# -*- coding: utf-8 -*-
"""SQLAlchemy ORM models for lnwork_cas."""

from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from sqlalchemy import (
    Boolean,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from lnwork_cas.db.base import Base, UTCDateTime, new_uuid, utc_now


class User(Base):
    __tablename__ = "cas_users"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_uuid)
    username: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    display_name: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    phone: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    email: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    department: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    job_title: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    avatar_url: Mapped[str] = mapped_column(String(512), nullable=False, default="")

    is_super_admin: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="active", index=True)

    # Password lifecycle & security fields
    must_change_password: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_temp_password: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    temp_password_expires_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True)
    password_changed_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utc_now)
    password_never_expires: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    # Brute-force protection
    failed_login_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    locked_until: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True)

    # User portal preference
    default_subsystem_id: Mapped[Optional[str]] = mapped_column(
        String(32), ForeignKey("cas_subsystems.id", ondelete="SET NULL"), nullable=True
    )
    remark: Mapped[str] = mapped_column(Text, nullable=False, default="")

    last_login_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True)
    last_login_ip: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utc_now, onupdate=utc_now)

    password_histories: Mapped[List["PasswordHistory"]] = relationship(
        back_populates="user", cascade="all, delete-orphan", passive_deletes=True
    )
    sessions: Mapped[List["CasSession"]] = relationship(
        back_populates="user", cascade="all, delete-orphan", passive_deletes=True
    )


class PasswordHistory(Base):
    __tablename__ = "cas_password_histories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("cas_users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utc_now)

    user: Mapped["User"] = relationship(back_populates="password_histories")


class Subsystem(Base):
    __tablename__ = "cas_subsystems"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_uuid)
    app_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    icon_url: Mapped[str] = mapped_column(Text, nullable=False, default="")

    # CAS service registration & Single Logout
    cas_callback_url: Mapped[str] = mapped_column(String(512), nullable=False)
    cas_login_url: Mapped[str] = mapped_column(String(512), nullable=False, default="")
    slo_url: Mapped[str] = mapped_column(String(512), nullable=False, default="")
    slo_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    # Subsystem authorization secret (only SHA-256 hash stored)
    app_secret_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    app_secret_prefix: Mapped[str] = mapped_column(String(16), nullable=False, default="")
    expires_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True)

    show_home: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=100)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="active", index=True)

    created_by: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utc_now, onupdate=utc_now)

    shortcuts: Mapped[List["SubsystemShortcut"]] = relationship(
        back_populates="subsystem", cascade="all, delete-orphan", passive_deletes=True
    )


class SubsystemShortcut(Base):
    __tablename__ = "cas_subsystem_shortcuts"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_uuid)
    subsystem_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("cas_subsystems.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    target_url: Mapped[str] = mapped_column(String(512), nullable=False)
    icon_url: Mapped[str] = mapped_column(Text, nullable=False, default="")
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=100)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="active")
    remark: Mapped[str] = mapped_column(String(256), nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utc_now, onupdate=utc_now)

    subsystem: Mapped["Subsystem"] = relationship(back_populates="shortcuts")


class CasSession(Base):
    """SSO Ticket-Granting Session (TGC) or restricted password-change-only session."""

    __tablename__ = "cas_sessions"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_uuid)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    user_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("cas_users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # "sso" (full SSO session) | "password_change" (restricted token only allowed to change password)
    token_type: Mapped[str] = mapped_column(String(24), nullable=False, default="sso", index=True)
    remember_me: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    client_ip: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    user_agent: Mapped[str] = mapped_column(String(512), nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utc_now)
    last_seen_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utc_now)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, index=True)
    revoked_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True, index=True)

    user: Mapped["User"] = relationship(back_populates="sessions")
    registered_services: Mapped[List["CasSessionService"]] = relationship(
        back_populates="session", cascade="all, delete-orphan", passive_deletes=True
    )


class CasSessionService(Base):
    """Tracks services authenticated under a CasSession for CAS 3.0 Single Logout (SLO)."""

    __tablename__ = "cas_session_services"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("cas_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    subsystem_id: Mapped[Optional[str]] = mapped_column(
        String(32), ForeignKey("cas_subsystems.id", ondelete="SET NULL"), nullable=True
    )
    ticket: Mapped[str] = mapped_column(String(128), nullable=False)
    service_url: Mapped[str] = mapped_column(String(512), nullable=False)
    slo_url: Mapped[str] = mapped_column(String(512), nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utc_now)

    session: Mapped["CasSession"] = relationship(back_populates="registered_services")


class ServiceTicket(Base):
    """Short-lived single-use CAS 3.0 Service Ticket (ST-...)."""

    __tablename__ = "cas_service_tickets"

    ticket: Mapped[str] = mapped_column(String(128), primary_key=True)
    session_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("cas_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("cas_users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    subsystem_id: Mapped[Optional[str]] = mapped_column(
        String(32), ForeignKey("cas_subsystems.id", ondelete="SET NULL"), nullable=True
    )
    service_url: Mapped[str] = mapped_column(String(1024), nullable=False)
    renew: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utc_now)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, index=True)
    consumed_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True)


class CaptchaChallenge(Base):
    __tablename__ = "cas_captcha_challenges"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_uuid)
    answer_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    client_ip: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utc_now)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, index=True)
    consumed_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True)


class LoginAttempt(Base):
    __tablename__ = "cas_login_attempts"
    __table_args__ = (
        Index("ix_cas_login_attempts_ip_time", "client_ip", "created_at"),
        Index("ix_cas_login_attempts_user_time", "username", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(64), nullable=False)
    client_ip: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    succeeded: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    reason: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utc_now)


class SystemConfig(Base):
    __tablename__ = "cas_system_configs"

    config_key: Mapped[str] = mapped_column(String(64), primary_key=True)
    config_value: Mapped[str] = mapped_column(Text, nullable=False, default="")
    category: Mapped[str] = mapped_column(String(32), nullable=False, default="general", index=True)
    description: Mapped[str] = mapped_column(String(256), nullable=False, default="")
    updated_by: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utc_now, onupdate=utc_now)


class AuditLog(Base):
    __tablename__ = "cas_audit_logs"
    __table_args__ = (
        Index("ix_cas_audit_logs_created_at", "created_at"),
        Index("ix_cas_audit_logs_action_time", "action", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    actor_user_id: Mapped[Optional[str]] = mapped_column(String(32), nullable=True, index=True)
    actor_username: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    target_type: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    target_id: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="success")
    client_ip: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    user_agent: Mapped[str] = mapped_column(String(512), nullable=False, default="")
    detail_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utc_now)

# -*- coding: utf-8 -*-
"""Security and administrative audit log service."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from lnwork_cas.db.base import iso_or_none, utc_now
from lnwork_cas.db.database import Database
from lnwork_cas.db.models import AuditLog


def record_audit_in_session(
    session: Session,
    *,
    action: str,
    actor_user_id: Optional[str] = None,
    actor_username: str = "",
    target_type: str = "",
    target_id: str = "",
    status: str = "success",
    client_ip: str = "",
    user_agent: str = "",
    detail: Optional[Dict[str, Any]] = None,
) -> None:
    entry = AuditLog(
        actor_user_id=actor_user_id,
        actor_username=(actor_username or "")[:64],
        action=action[:64],
        target_type=(target_type or "")[:32],
        target_id=(target_id or "")[:64],
        status=status[:16],
        client_ip=(client_ip or "")[:64],
        user_agent=(user_agent or "")[:512],
        detail_json=json.dumps(detail or {}, ensure_ascii=False),
        created_at=utc_now(),
    )
    session.add(entry)


def record_audit(db: Database, **kwargs: Any) -> None:
    with db.session() as s:
        record_audit_in_session(s, **kwargs)


def serialize_audit_log(row: AuditLog) -> Dict[str, Any]:
    try:
        detail = json.loads(row.detail_json or "{}")
    except Exception:
        detail = {}
    return {
        "id": row.id,
        "actor_user_id": row.actor_user_id,
        "actor_username": row.actor_username,
        "action": row.action,
        "target_type": row.target_type,
        "target_id": row.target_id,
        "status": row.status,
        "client_ip": row.client_ip,
        "user_agent": row.user_agent,
        "detail": detail,
        "created_at": iso_or_none(row.created_at),
    }


def list_audit_logs(
    db: Database,
    *,
    page: int = 1,
    page_size: int = 20,
    keyword: str = "",
    action: str = "",
    status: str = "",
    start_time: Optional[str] = None,
    end_time: Optional[str] = None,
) -> Dict[str, Any]:
    page = max(1, int(page))
    page_size = max(1, min(int(page_size), 100))

    stmt = select(AuditLog)
    count_stmt = select(func.count()).select_from(AuditLog)

    filters = []
    kw = (keyword or "").strip()
    if kw:
        like = f"%{kw}%"
        filters.append(
            (AuditLog.actor_username.ilike(like))
            | (AuditLog.client_ip.ilike(like))
            | (AuditLog.target_id.ilike(like))
            | (AuditLog.detail_json.ilike(like))
        )
    if action:
        filters.append(AuditLog.action == action.strip())
    if status:
        filters.append(AuditLog.status == status.strip())
    if start_time:
        dt = _parse_iso_dt(start_time)
        if dt:
            filters.append(AuditLog.created_at >= dt)
    if end_time:
        dt = _parse_iso_dt(end_time)
        if dt:
            filters.append(AuditLog.created_at <= dt)

    if filters:
        stmt = stmt.where(*filters)
        count_stmt = count_stmt.where(*filters)

    with db.read_session() as s:
        total = int(s.execute(count_stmt).scalar_one() or 0)
        rows = (
            s.execute(
                stmt.order_by(AuditLog.id.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
            .scalars()
            .all()
        )
    items: List[Dict[str, Any]] = [serialize_audit_log(r) for r in rows]
    return {"items": items, "total": total, "page": page, "page_size": page_size}


def _parse_iso_dt(value: str) -> Optional[datetime]:
    try:
        raw = value.strip()
        if raw.endswith("Z"):
            raw = raw[:-1] + "+00:00"
        dt = datetime.fromisoformat(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except Exception:
        return None

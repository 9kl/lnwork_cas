# -*- coding: utf-8 -*-
"""Unified JSON API response envelope helpers."""

from __future__ import annotations

import json
from typing import Any


def success_response(data: Any = None, message: str = "ok", **kwargs: Any) -> str:
    payload: dict[str, Any] = {"code": 0, "message": message, "data": data, "error": None}
    payload.update(kwargs)
    return json.dumps(payload, ensure_ascii=False)


def error_response(message: str, code: int = -1, data: Any = None, **kwargs: Any) -> str:
    payload: dict[str, Any] = {"code": code, "message": message, "data": data, "error": message}
    payload.update(kwargs)
    return json.dumps(payload, ensure_ascii=False)

# -*- coding: utf-8 -*-
"""Typed domain errors for services."""

from __future__ import annotations

from typing import Any, Optional


class ServiceError(Exception):
    def __init__(
        self,
        message: str,
        *,
        status: int = 400,
        code: int = -1,
        data: Optional[Any] = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status = status
        self.code = code
        self.data = data

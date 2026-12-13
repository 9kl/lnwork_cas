# -*- coding: utf-8 -*-
"""Non-overlapping periodic background jobs on dedicated Twisted thread pools."""

from __future__ import annotations

import logging
import threading
import time
from typing import Any, Callable, Dict, List

from twisted.internet import defer, threads
from twisted.internet.task import LoopingCall
from twisted.python.threadpool import ThreadPool

logger = logging.getLogger("lnwork_cas")

_jobs: List["PeriodicJob"] = []
_registry_lock = threading.Lock()


def register(jobs: List["PeriodicJob"]) -> None:
    global _jobs
    with _registry_lock:
        _jobs = list(jobs)


def status() -> Dict[str, Any]:
    with _registry_lock:
        jobs = list(_jobs)
    now = time.time()
    return {"server_time": now, "jobs": [job.snapshot(now) for job in jobs]}


class PeriodicJob:
    def __init__(self, name: str, label: str, interval: int, action: Callable[[], Any], *, reactor) -> None:
        self.name = name
        self.label = label
        self.interval = interval
        self.action = action
        self.reactor = reactor
        self.pool = ThreadPool(minthreads=1, maxthreads=1, name=name)
        self.loop = LoopingCall(self._tick)
        self.loop.clock = reactor
        self._lock = threading.Lock()
        self._done = None
        self._inflight = None
        self._enabled = False
        self._pending = False
        self._data: Dict[str, Any] = dict(
            queued_at=0.0,
            started_at=0.0,
            finished_at=0.0,
            last_success_at=0.0,
            last_duration_ms=None,
            consecutive_failures=0,
            total_runs=0,
            last_error="",
            last_result=None,
        )

    def start(self) -> None:
        self.pool.start()
        with self._lock:
            self._enabled = True
        self._done = self.loop.start(self.interval, now=True)
        self._done.addErrback(self._loop_failed)

    def _tick(self):
        with self._lock:
            if self._pending:
                return self._inflight or defer.succeed(None)
            self._pending = True
            self._data.update(queued_at=time.time(), started_at=0.0)
        d = defer.maybeDeferred(threads.deferToThreadPool, self.reactor, self.pool, self._execute)
        self._inflight = d
        d.addErrback(self._dispatch_failed)
        return d

    def _execute(self) -> None:
        began = time.monotonic()
        with self._lock:
            self._data.update(started_at=time.time(), total_runs=self._data["total_runs"] + 1)
        try:
            result = self.action()
        except Exception as exc:
            self._failure(type(exc).__name__)
        else:
            with self._lock:
                self._data.update(
                    last_success_at=time.time(),
                    consecutive_failures=0,
                    last_error="",
                    last_result=result,
                )
        finally:
            with self._lock:
                self._pending = False
                self._data.update(
                    finished_at=time.time(),
                    last_duration_ms=round((time.monotonic() - began) * 1000, 1),
                )

    def _failure(self, error: str) -> None:
        with self._lock:
            self._data.update(
                consecutive_failures=self._data["consecutive_failures"] + 1,
                last_error=error,
                last_result=None,
            )
        logger.error("Background job %s failed (%s); next cycle will retry", self.name, error)

    def _dispatch_failed(self, failure):
        self._failure(failure.type.__name__)
        with self._lock:
            self._pending = False
            self._data.update(finished_at=time.time(), last_duration_ms=None)
        return None

    def _loop_failed(self, failure):
        self._failure(failure.type.__name__)
        with self._lock:
            self._enabled = False
        logger.error("Background job %s timer stopped", self.name)
        return None

    def stop_timer(self):
        with self._lock:
            self._enabled = False
        if self.loop.running:
            self.loop.stop()
        return defer.DeferredList([d for d in (self._done, self._inflight) if d is not None])

    def close_pool(self) -> None:
        self.pool.stop()

    def snapshot(self, now: float) -> Dict[str, Any]:
        with self._lock:
            data = dict(self._data)
            overdue_after = max(15, self.interval * 3)
            if not self._enabled:
                state = "stopped"
            elif self._pending:
                state = (
                    "overdue"
                    if now - data["queued_at"] >= overdue_after
                    else "running"
                    if data["started_at"]
                    else "queued"
                )
            elif data["consecutive_failures"]:
                state = "failed"
            elif not data["last_success_at"]:
                state = "waiting"
            elif now - data["last_success_at"] >= overdue_after:
                state = "overdue"
            else:
                state = "healthy"
            data.update(
                name=self.name,
                label=self.label,
                interval=self.interval,
                state=state,
                current_duration_ms=round((now - data["queued_at"]) * 1000, 1) if self._pending else None,
            )
            return data

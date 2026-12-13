# -*- coding: utf-8 -*-
"""Twisted service launcher for lnwork_cas."""

from __future__ import annotations

import logging

from twisted.internet import defer, reactor, threads
from twisted.web import server

from lnwork_cas.config import conf
from lnwork_cas.db import get_database
from lnwork_cas.services.background import PeriodicJob, register
from lnwork_cas.services.cas_service import cleanup_expired_records
from lnwork_cas.web.resources.root import RootResource

logger = logging.getLogger("lnwork_cas")


class ServiceLauncher:
    def __init__(self) -> None:
        self._jobs: list[PeriodicJob] = []
        self._startup_failed = False

    def configure_services(self) -> None:
        reactor.callWhenRunning(self._setup_services)
        reactor.addSystemEventTrigger("before", "shutdown", self._shutdown)
        logger.info("正在启动 %s ...", conf.app_title)
        reactor.run()
        if self._startup_failed:
            raise SystemExit(1)

    def _setup_services(self) -> None:
        try:
            db = get_database()
            self._jobs = [
                PeriodicJob(
                    "cas-cleanup",
                    "过期票据/会话/验证码清理",
                    conf.cleanup_interval,
                    lambda: cleanup_expired_records(db),
                    reactor=reactor,
                ),
            ]
            register(self._jobs)
            for job in self._jobs:
                job.start()

            root = RootResource()
            site = server.Site(root, parsePOSTFormSubmission=False)
            reactor.listenTCP(conf.web_port, site, interface=conf.web_host)
            logger.info("CAS 服务已监听 http://%s:%s (入口 /cas/login)", conf.web_host, conf.web_port)
        except Exception as exc:
            self._startup_failed = True
            logger.exception("服务启动失败: %s", exc)
            reactor.stop()

    def _shutdown(self):
        logger.info("正在停止 %s ...", conf.app_title)
        jobs = list(self._jobs)
        pending = defer.DeferredList([job.stop_timer() for job in jobs])

        def stop_workers(_result):
            for job in jobs:
                job.close_pool()
            try:
                get_database().dispose()
            except Exception:
                pass

        pending.addBoth(lambda res: threads.deferToThread(stop_workers, res))
        return pending

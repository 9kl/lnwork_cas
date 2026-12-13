# -*- coding: utf-8 -*-
"""Root Twisted web resource mounting SPA shell, /ui static bundle, /cas protocol, and /api."""

from __future__ import annotations

from pathlib import Path

from twisted.web.resource import Resource

from lnwork_cas.config import conf
from lnwork_cas.web.resources.api import ApiResource
from lnwork_cas.web.resources.cas import CasProtocolResource
from lnwork_cas.web.resources.spa import AssetsFile, SpaShellResource, UiFile


class RootResource(Resource):
    def __init__(self) -> None:
        super().__init__()
        self.api_resource = ApiResource()
        self.cas_resource = CasProtocolResource()
        self.spa_resource = SpaShellResource()
        ui_dir = Path(__file__).resolve().parents[1] / "ui"
        ui_dir.mkdir(parents=True, exist_ok=True)
        self.ui_resource = UiFile(str(ui_dir))

        assets_path = Path(conf.assets_dir)
        (assets_path / "backgrounds").mkdir(parents=True, exist_ok=True)
        (assets_path / "icons").mkdir(parents=True, exist_ok=True)
        self.assets_resource = AssetsFile(str(assets_path))
        self.assets_prefix_bytes = conf.assets_url_prefix.strip("/").encode("utf-8") or b"assets"

        self.putChild(b"", self.spa_resource)
        self.putChild(b"favicon.ico", UiFile(str(ui_dir / "favicon.ico")))
        self.putChild(b"api", self.api_resource)
        self.putChild(b"cas", self.cas_resource)
        self.putChild(b"ui", self.ui_resource)
        self.putChild(self.assets_prefix_bytes, self.assets_resource)

    def getChild(self, path, request):
        if path == b"":
            return self.spa_resource
        if path == b"favicon.ico":
            return UiFile(str(Path(__file__).resolve().parents[1] / "ui" / "favicon.ico"))
        if path == b"api":
            return self.api_resource
        if path == b"cas":
            return self.cas_resource
        if path == b"ui":
            return self.ui_resource
        if path == self.assets_prefix_bytes:
            return self.assets_resource
        return Resource.getChild(self, path, request)

    def render_GET(self, request):
        return self.spa_resource.render_GET(request)

# -*- coding: utf-8 -*-
"""Read-only static asset directory scanner and URL resolver (zero-upload design)."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List
from urllib.parse import quote, urlparse

from lnwork_cas.config import conf
from lnwork_cas.services.errors import ServiceError

ASSET_CATEGORIES: Dict[str, set[str]] = {
    "backgrounds": {".png", ".jpg", ".jpeg", ".webp", ".mp4"},
    "icons": {".png", ".jpg", ".jpeg", ".webp", ".ico"},
}

VIDEO_EXTS = {".mp4"}


def is_safe_asset_filename(filename: str, category: str) -> bool:
    """Strictly validate a single-segment filename against path traversal and extension whitelist."""
    if not isinstance(filename, str):
        return False
    name = filename.strip()
    if not name or len(name) > 128:
        return False
    if name.startswith(".") or "/" in name or "\\" in name or ".." in name or "\x00" in name:
        return False
    allowed = ASSET_CATEGORIES.get(category)
    if not allowed:
        return False
    ext = Path(name).suffix.lower()
    return ext in allowed


def validate_asset_reference(value: str, category: str, *, field_label: str = "资源") -> str:
    """
    Validate an asset reference saved in DB:
    - empty string -> ""
    - full http(s):// or /... path -> accepted for backwards compatibility
    - bare filename -> must pass strict single-segment filename & extension whitelist
    """
    val = (value or "").strip()
    if not val:
        return ""
    if len(val) > 512:
        raise ServiceError(f"{field_label}路径长度不能超过 512 个字符")
    lower = val.lower()
    if lower.startswith("http://") or lower.startswith("https://") or val.startswith("/"):
        return val
    if not is_safe_asset_filename(val, category):
        exts = ", ".join(sorted(ASSET_CATEGORIES.get(category, set())))
        raise ServiceError(f"{field_label}文件名不合法（仅允许单层文件名，支持格式：{exts}）")
    return val


def detect_media_type(value: str) -> str:
    val = (value or "").strip()
    if not val:
        return ""
    parsed = urlparse(val)
    path_part = parsed.path or val
    ext = Path(path_part).suffix.lower()
    return "video" if ext in VIDEO_EXTS else "image"


def resolve_asset_url(value: str, category: str) -> str:
    """Resolve stored bare filename into URL with `?v=<mtime>` cache-buster, or preserve full URL."""
    val = (value or "").strip()
    if not val:
        return ""
    lower = val.lower()
    if lower.startswith("http://") or lower.startswith("https://") or val.startswith("/"):
        return val
    if not is_safe_asset_filename(val, category):
        return ""
    prefix = conf.assets_url_prefix.rstrip("/")
    url = f"{prefix}/{category}/{quote(val)}"
    file_path = Path(conf.assets_dir) / category / val
    try:
        if file_path.is_file():
            mtime = int(file_path.stat().st_mtime)
            url = f"{url}?v={mtime}"
    except OSError:
        pass
    return url


def list_assets(category: str) -> Dict[str, Any]:
    cat = (category or "").strip().lower()
    allowed = ASSET_CATEGORIES.get(cat)
    if not allowed:
        raise ServiceError("无效的资源分类，仅支持 backgrounds 或 icons")

    base_dir = Path(conf.assets_dir) / cat
    base_dir.mkdir(parents=True, exist_ok=True)
    prefix = conf.assets_url_prefix.rstrip("/")

    items: List[Dict[str, Any]] = []
    for entry in sorted(base_dir.iterdir(), key=lambda p: p.name.lower()):
        if not entry.is_file():
            continue
        name = entry.name
        if not is_safe_asset_filename(name, cat):
            continue
        try:
            st = entry.stat()
        except OSError:
            continue
        mtime = int(st.st_mtime)
        items.append(
            {
                "filename": name,
                "category": cat,
                "media_type": detect_media_type(name),
                "size": int(st.st_size),
                "mtime": mtime,
                "url": f"{prefix}/{cat}/{quote(name)}?v={mtime}",
            }
        )

    return {
        "category": cat,
        "directory": str(base_dir),
        "url_prefix": f"{prefix}/{cat}",
        "allowed_extensions": sorted(allowed),
        "items": items,
    }

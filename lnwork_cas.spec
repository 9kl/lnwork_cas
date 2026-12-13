# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for LSYODS Windows EXE builds (supports plain & Cython Wheel)."""

import ast
import os
from importlib.machinery import EXTENSION_SUFFIXES
from importlib.metadata import distribution
from importlib.util import find_spec
from pathlib import Path

from PyInstaller.utils.hooks import copy_metadata

project = Path(SPECPATH)
installed = distribution("lnwork_cas")
package = Path(installed.locate_file("lnwork_cas")).resolve()
spec = find_spec("lnwork_cas")
active = Path(next(iter(spec.submodule_search_locations))).resolve()

if not package.is_dir() or active != package or package == (project / "src/lnwork_cas").resolve():
    raise RuntimeError("Build and install the lnwork_cas wheel in an isolated environment before building EXE")

hiddenimports = [
    "sqlalchemy.dialects.postgresql.psycopg",
    "sqlalchemy.dialects.sqlite.pysqlite",
    "psycopg",
    "psycopg_binary",
    "gmssl",
    "gmssl.sm2",
    "gmssl.sm3",
    "gmssl.func",
    "PIL",
    "PIL.Image",
    "PIL.ImageDraw",
    "PIL.ImageFont",
    "PIL.ImageFilter",
    "twisted.web.server",
    "twisted.web.resource",
    "twisted.web.static",
    "twisted.internet.reactor",
    "twisted.internet.task",
    "twisted.internet.threads",
    "yaml",
    "urllib3",
]

compiled = set()
# PyInstaller cannot inspect imports inside Cython extensions; derive them from build-time sources.
for source in (project / "src/lnwork_cas").rglob("*.py"):
    for node in ast.walk(ast.parse(source.read_text(encoding="utf-8-sig"))):
        if isinstance(node, ast.Import):
            hiddenimports.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            hiddenimports.append(node.module)
            for alias in node.names:
                candidate = f"{node.module}.{alias.name}"
                try:
                    if alias.name != "*" and find_spec(candidate) is not None:
                        hiddenimports.append(candidate)
                except (ImportError, AttributeError, ValueError):
                    pass

for path in package.rglob("*"):
    if not path.is_file():
        continue
    suffix = next((s for s in EXTENSION_SUFFIXES if path.name.endswith(s)), None)
    if suffix:
        name = path.name[: -len(suffix)]
    elif path.suffix == ".py":
        name = path.stem
    else:
        continue
    parts = ["lnwork_cas", *path.relative_to(package).parts[:-1]]
    if name != "__init__":
        parts.append(name)
    module = ".".join(parts)
    hiddenimports.append(module)
    if suffix:
        compiled.add(module)

protected = ()
if os.environ.get("LSYODS_BUILD_CYTHONIZE", "0") == "1":
    tree = ast.parse((project / "setup.py").read_text(encoding="utf-8"))
    protected = next(
        ast.literal_eval(node.value)
        for node in tree.body
        if isinstance(node, ast.Assign)
        and any(isinstance(t, ast.Name) and t.id == "PROTECTED_MODULES" for t in node.targets)
    )
    missing_compiled = set(protected) - compiled
    if missing_compiled:
        raise RuntimeError(f"Cython EXE requires the compiled wheel: {sorted(missing_compiled)}")

datas = copy_metadata("lnwork_cas")
for rel in ("logger.conf", "config.yml", "web/ui"):
    src_path = package / rel
    if src_path.exists():
        target = Path(rel).as_posix() if src_path.is_dir() else Path(rel).parent.as_posix()
        dest = "lnwork_cas" if target in {"", "."} else f"lnwork_cas/{target}"
        datas.append((str(src_path), dest))

icon_path = project / "frontend/public/favicon.ico"
exe_icon = str(icon_path) if icon_path.is_file() else None

a = Analysis(
    [str(project / "bootstrap.py")],
    pathex=[],
    binaries=[],
    datas=datas,
    hiddenimports=sorted(set(hiddenimports)),
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)

if os.environ.get("LSYODS_BUILD_CYTHONIZE", "0") == "1":
    leaked = set(protected) & {entry[0] for entry in a.pure}
    if leaked:
        raise RuntimeError(f"Protected modules collected as Python bytecode: {sorted(leaked)}")

pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="lnwork_cas",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,
    contents_directory=".",
    icon=exe_icon,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="lnwork_cas",
)

"""LSYODS build entry supporting pure-Python and selective Cython Wheel builds.

Distribution metadata (name, version, dependencies, package_data) is kept solely
in pyproject.toml to avoid duplicate definitions.
"""

from __future__ import annotations

import os
from pathlib import Path

from setuptools import Extension, setup
from setuptools.command.build import build as _build
from setuptools.command.build_ext import build_ext as _build_ext
from setuptools.command.build_py import build_py as _build_py

BUILD_MODE = os.environ.get("LSYODS_BUILD_CYTHONIZE", "0").strip()
if BUILD_MODE not in {"0", "1"}:
    raise RuntimeError("LSYODS_BUILD_CYTHONIZE must be 0 or 1")

CYTHON_ENABLED = BUILD_MODE == "1"

# Compile application implementation modules in Cython mode.
# Package __init__.py files, the thin __main__.py loader, and SQLAlchemy 2.0 ORM
# declarative model definitions (which rely on runtime PEP-563 Mapped[] annotations)
# stay as ordinary Python modules.
EXEMPT_MODULES = frozenset(
    {
        "lnwork_cas.__main__",
        "lnwork_cas.db.models",
    }
)

PROTECTED_MODULES = (
    "lnwork_cas.cli",
    "lnwork_cas.config",
    "lnwork_cas.db.base",
    "lnwork_cas.db.database",
    "lnwork_cas.db.schema",
    "lnwork_cas.responses",
    "lnwork_cas.security.captcha",
    "lnwork_cas.security.password",
    "lnwork_cas.security.rate_limit",
    "lnwork_cas.security.sm2",
    "lnwork_cas.service",
    "lnwork_cas.services.asset_service",
    "lnwork_cas.services.audit_service",
    "lnwork_cas.services.auth_service",
    "lnwork_cas.services.background",
    "lnwork_cas.services.cas_service",
    "lnwork_cas.services.config_service",
    "lnwork_cas.services.errors",
    "lnwork_cas.services.subsystem_service",
    "lnwork_cas.services.user_service",
    "lnwork_cas.web.helpers",
    "lnwork_cas.web.request_dispatch",
    "lnwork_cas.web.resources.cas",
    "lnwork_cas.web.resources.root",
    "lnwork_cas.web.resources.spa",
)

COMPILED_MODULES = frozenset(PROTECTED_MODULES if CYTHON_ENABLED else ())


def validate_protected_modules() -> None:
    implementation = {
        ".".join(path.relative_to("src").with_suffix("").parts)
        for path in Path("src/lnwork_cas").rglob("*.py")
        if path.name != "__init__.py"
    } - EXEMPT_MODULES
    expected = set(PROTECTED_MODULES)
    if implementation != expected or len(PROTECTED_MODULES) != len(expected):
        missing = sorted(implementation - expected)
        stale = sorted(expected - implementation)
        raise RuntimeError(
            f"Update PROTECTED_MODULES for application changes: missing={missing} stale={stale}"
        )


def parallel_jobs() -> int:
    try:
        value = int(os.environ.get("LSYODS_BUILD_PARALLEL_JOBS", "5"))
    except ValueError as exc:
        raise RuntimeError("LSYODS_BUILD_PARALLEL_JOBS must be an integer") from exc
    if not 1 <= value <= 64:
        raise RuntimeError("LSYODS_BUILD_PARALLEL_JOBS must be between 1 and 64")
    return value


class Build(_build):
    def finalize_options(self) -> None:
        # Isolate pure and Cython build_lib directories so switching modes never leaks files.
        if self.build_base == "build":
            self.build_base = "build/cython-wheel" if CYTHON_ENABLED else "build/pure-wheel"
        super().finalize_options()


class BuildPy(_build_py):
    def find_package_modules(self, package, package_dir):
        modules = super().find_package_modules(package, package_dir)
        return [
            (package_name, module_name, filename)
            for package_name, module_name, filename in modules
            if f"{package_name}.{module_name}" not in COMPILED_MODULES
        ]

    def run(self) -> None:
        if not Path("src/lnwork_cas/web/ui/index.html").is_file():
            raise RuntimeError(
                "Missing built Vue UI (src/lnwork_cas/web/ui/index.html). "
                "Run `cd frontend && npm ci && npm run build` before packaging."
            )
        super().run()
        for module_name in COMPILED_MODULES:
            leaked = Path(self.build_lib).joinpath(*module_name.split(".")).with_suffix(".py")
            if leaked.exists():
                raise RuntimeError(f"Stale source in Cython build; clean build directory first: {leaked}")


class BuildExt(_build_ext):
    def finalize_options(self) -> None:
        super().finalize_options()
        # Preserve explicit --parallel passed by LSYODS Agent if supplied.
        if self.parallel is None:
            self.parallel = parallel_jobs()


def make_extensions():
    validate_protected_modules()
    if not CYTHON_ENABLED:
        return []
    if not PROTECTED_MODULES:
        raise RuntimeError("Cython mode requires at least one selected module")

    from Cython.Build import cythonize

    extensions = []
    for module_name in PROTECTED_MODULES:
        source = Path("src").joinpath(*module_name.split(".")).with_suffix(".py")
        if not source.is_file():
            raise RuntimeError(f"Selected module source is missing: {source}")
        extensions.append(Extension(module_name, [source.as_posix()]))

    return cythonize(
        extensions,
        build_dir="build/cython",
        compiler_directives={
            "language_level": "3",
            "binding": True,
            "annotation_typing": False,
        },
        annotate=False,
        # Translation is serial; build_ext controls C compiler parallelism.
        nthreads=0,
    )


if __name__ == "__main__":
    setup(
        ext_modules=make_extensions(),
        cmdclass={
            "build": Build,
            "build_py": BuildPy,
            "build_ext": BuildExt,
        },
        zip_safe=False,
    )

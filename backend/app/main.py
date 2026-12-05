"""Application factory (WO-002). Domain WOs never edit this file: put ``router`` in modules/<name>/router.py."""
from __future__ import annotations

import importlib
import importlib.util
import pkgutil
from collections.abc import Sequence

from fastapi import APIRouter, FastAPI
from sqlalchemy.engine import Engine

from app.core import handlers
from app.core.config import Settings
from app.core.files import router as files_router
from app.core.health import router as health_router
from app.core.middleware import CorrelationIdMiddleware

API_PREFIX = "/api/v1"


def register_module_routers(api: APIRouter, package_name: str) -> list[str]:
    """Include ``<package>.<module>.router.router`` for every sub-package that has a router.py.

    Import errors inside a router.py propagate (never swallowed). A router.py without ``router`` is an error.
    """
    package = importlib.import_module(package_name)
    registered: list[str] = []
    for info in sorted(pkgutil.iter_modules(package.__path__), key=lambda i: i.name):
        if not info.ispkg:
            continue
        mod_name = f"{package_name}.{info.name}.router"
        if importlib.util.find_spec(mod_name) is None:
            continue
        mod = importlib.import_module(mod_name)
        router = getattr(mod, "router", None)
        if not isinstance(router, APIRouter):
            raise RuntimeError(f"{mod_name} must define `router: APIRouter`")
        api.include_router(router)
        registered.append(mod_name)
    return registered


def create_app(
    settings: Settings | None = None,
    *,
    module_packages: Sequence[str] = ("app.modules",),
    extra_routers: Sequence[APIRouter] = (),
    engine: Engine | None = None,
) -> FastAPI:
    app = FastAPI(title="Crop Data Twin Platform API")
    resolved = settings if settings is not None else Settings.from_env()
    resolved.validate_jwt_key()  # QA-D-003: a missing/weak signing key stops start-up, not the first request
    app.state.settings = resolved
    app.state.engine = engine  # otherwise built lazily on first DB use
    app.add_middleware(CorrelationIdMiddleware)
    handlers.install(app)

    api = APIRouter(prefix=API_PREFIX)
    api.include_router(health_router)
    api.include_router(files_router)  # WO-007: GET /files/{file_id}
    for pkg in module_packages:
        register_module_routers(api, pkg)
    for r in extra_routers:
        api.include_router(r)
    app.include_router(api)
    return app

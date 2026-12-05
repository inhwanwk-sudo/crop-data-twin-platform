"""App factory, health, router auto-registration, settings. WO-002 foundation tests; no TC ids."""
from __future__ import annotations

import pytest
from app.core.config import ConfigError, Settings
from app.main import create_app


def test_health_under_api_v1_without_database(make_client):
    resp = make_client().get("/api/v1/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_health_not_served_without_prefix(make_client):
    assert make_client().get("/health").status_code == 404


def test_routers_in_modules_are_registered_under_api_v1(tmp_path, monkeypatch, make_client):
    pkg = tmp_path / "wo002_dummy_modules"
    for name in ("alpha", "beta", "no_router"):
        (pkg / name).mkdir(parents=True)
        (pkg / name / "__init__.py").write_text("")
    (pkg / "__init__.py").write_text("")
    for name in ("alpha", "beta"):
        (pkg / name / "router.py").write_text(
            "from fastapi import APIRouter\n"
            "router = APIRouter()\n"
            f"@router.get('/{name}-ping')\n"
            "def ping():\n"
            f"    return {{'module': '{name}'}}\n"
        )
    monkeypatch.syspath_prepend(str(tmp_path))
    c = make_client(module_packages=("wo002_dummy_modules",))
    assert c.get("/api/v1/alpha-ping").json() == {"module": "alpha"}
    assert c.get("/api/v1/beta-ping").json() == {"module": "beta"}
    assert c.get("/alpha-ping").status_code == 404
    assert c.get("/api/v1/health").status_code == 200


def test_router_module_without_router_attribute_fails_loudly(tmp_path, monkeypatch, settings):
    pkg = tmp_path / "wo002_bad_modules"
    (pkg / "bad").mkdir(parents=True)
    (pkg / "__init__.py").write_text("")
    (pkg / "bad" / "__init__.py").write_text("")
    (pkg / "bad" / "router.py").write_text("x = 1\n")
    monkeypatch.syspath_prepend(str(tmp_path))
    with pytest.raises(RuntimeError, match="router"):
        create_app(settings=settings, module_packages=("wo002_bad_modules",))


def test_broken_router_import_is_not_swallowed(tmp_path, monkeypatch, settings):
    pkg = tmp_path / "wo002_broken_modules"
    (pkg / "broken").mkdir(parents=True)
    (pkg / "__init__.py").write_text("")
    (pkg / "broken" / "__init__.py").write_text("")
    (pkg / "broken" / "router.py").write_text("raise ZeroDivisionError('boom')\n")
    monkeypatch.syspath_prepend(str(tmp_path))
    with pytest.raises(ZeroDivisionError):
        create_app(settings=settings, module_packages=("wo002_broken_modules",))


def test_default_modules_package_exists_and_app_builds(settings):
    app = create_app(settings=settings)
    assert "/api/v1/health" in app.openapi()["paths"]


# ---- settings ---------------------------------------------------------------

def test_settings_fail_clearly_when_required_variable_missing():
    with pytest.raises(ConfigError) as ei:
        Settings.from_env({})
    assert "DATABASE_URL" in str(ei.value)


def test_settings_error_message_never_contains_values():
    with pytest.raises(ConfigError) as ei:
        Settings.from_env({"DATABASE_URL": "", "JWT_SECRET_KEY": "super-secret-value"})
    assert "super-secret-value" not in str(ei.value)


def test_settings_read_values_and_repr_hides_secrets():
    s = Settings.from_env(
        {
            "DATABASE_URL": "postgresql://farm:pw-123@localhost/db",
            "DEV_SCHEMA": "test_0a1b2c3d",
            "JWT_SECRET_KEY": "jwt-secret-xyz",
            "UPLOAD_ROOT": "data/uploads",
        }
    )
    assert s.dev_schema == "test_0a1b2c3d"
    assert s.upload_root == "data/uploads"
    assert s.jwt_secret_key == "jwt-secret-xyz"
    text = repr(s)
    assert "pw-123" not in text and "jwt-secret-xyz" not in text


def test_settings_optional_variables_default_to_none():
    s = Settings.from_env({"DATABASE_URL": "postgresql://u:p@h/d"})
    assert s.dev_schema is None and s.jwt_secret_key is None and s.upload_root is None


# ---- DB engine ---------------------------------------------------------------

def test_engine_refuses_without_dev_schema_and_never_falls_back_to_public(settings):
    from app.core.db import build_engine
    from app.db.conn import DevSchemaMissing

    with pytest.raises(DevSchemaMissing, match="DEV_SCHEMA"):
        build_engine(settings)


def test_engine_rejects_public_or_unguarded_dev_schema():
    from app.core.db import build_engine

    s = Settings(database_url="postgresql://u:p@h/d", dev_schema="public")
    with pytest.raises(ValueError):
        build_engine(s)


def test_engine_is_lazy_and_search_path_has_temp_schema_first(monkeypatch):
    import app.core.db as core_db

    seen = {}
    real = core_db.create_engine

    def spy(url, **kw):
        seen.update(kw)
        return real(url, **kw)

    monkeypatch.setattr(core_db, "create_engine", spy)
    s = Settings(database_url="postgresql://u:p@localhost:5432/d", dev_schema="test_0a1b2c3d")
    eng = core_db.build_engine(s)  # must not connect (pool is created lazily)
    assert seen["connect_args"] == {"options": "-c search_path=test_0a1b2c3d,public"}
    assert eng.pool.checkedout() == 0
    eng.dispose()

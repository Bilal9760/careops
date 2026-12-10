import os
import subprocess
import sys
from pathlib import Path

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import ArgumentError, SQLAlchemyError

from app.core.config import Settings, get_settings
from app.core.database import (
    Base,
    SessionLocal,
    build_engine,
    get_engine,
    get_session_factory,
    validate_runtime_database_url,
)
from app.core.errors import ExternalServiceUnavailableError
from app.main import app, health_check
from app.models import *  # noqa: F401, F403
from app.core.db_base import NAMING_CONVENTION, Base as DbBase


def test_all_tenant_models_have_organization_id_and_utc_timestamps():
    tenant_tables = {
        "agents",
        "agent_executions",
        "workflows",
        "workflow_runs",
        "workflow_steps",
        "approvals",
        "approval_decisions",
        "patients",
        "clinicians",
        "clinician_schedules",
        "appointments",
        "enquiries",
        "documents",
        "tasks",
        "integrations",
        "audit_logs",
        "idempotency_records",
    }
    for name in tenant_tables:
        table = Base.metadata.tables[name]
        assert "organization_id" in table.c, f"{name} missing organization_id"
        if name != "audit_logs":
            assert "created_at" in table.c and "updated_at" in table.c


def test_alembic_migration_contains_rls_exclusion_and_audit_immutability():
    backend_root = Path(__file__).resolve().parent.parent
    cfg = Config(str(backend_root / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend_root / "alembic"))
    script = ScriptDirectory.from_config(cfg)
    revs = list(script.walk_revisions())
    assert len(revs) == 3

    migration_sql = (backend_root / "alembic" / "versions" / "001_initial_schema_rls.py").read_text(
        encoding="utf-8"
    )
    assert "CREATE EXTENSION IF NOT EXISTS btree_gist" in migration_sql
    assert "excl_appointments_no_overlap" in migration_sql
    assert "status IN ('Provisional AI Match', 'Confirmed', 'Checked In')" in migration_sql
    assert "prevent_audit_log_mutation" in migration_sql
    assert "REVOKE UPDATE, DELETE, TRUNCATE ON audit_logs FROM careops_app" in migration_sql
    assert "FORCE ROW LEVEL SECURITY" in migration_sql
    for op_verb in ("FOR SELECT", "FOR INSERT", "FOR UPDATE", "FOR DELETE"):
        assert op_verb in migration_sql
    checkpoint_migration = (
        backend_root / "alembic" / "versions" / "003_langgraph_checkpoint_schema.py"
    ).read_text(encoding="utf-8")
    assert "CREATE TABLE IF NOT EXISTS checkpoint_migrations" in checkpoint_migration
    assert "GRANT SELECT ON checkpoint_migrations" in checkpoint_migration
    assert "ON checkpoints, checkpoint_blobs, checkpoint_writes" in checkpoint_migration
    assert "INSERT INTO checkpoint_migrations" in checkpoint_migration


def test_alembic_can_import_base_when_database_url_is_empty():
    backend_root = Path(__file__).resolve().parent.parent
    env = os.environ.copy()
    env["DATABASE_URL"] = ""
    env["MIGRATION_DATABASE_URL"] = "postgresql+psycopg://postgres:secret@localhost:5432/postgres"
    script = (
        "from app.core.database import Base, NAMING_CONVENTION; "
        "from app.core.db_base import Base as DbBase; "
        "import app.models; "
        "assert Base is DbBase; "
        "assert Base.metadata.naming_convention == NAMING_CONVENTION; "
        "assert 'appointments' in Base.metadata.tables; "
        "assert 'audit_logs' in Base.metadata.tables; "
        "assert len(Base.metadata.tables) == 20; "
        "print('OK')"
    )
    proc = subprocess.run(
        [sys.executable, "-c", script],
        cwd=str(backend_root),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert "OK" in proc.stdout


def test_runtime_startup_requires_valid_database_url_and_never_falls_back(monkeypatch):
    monkeypatch.setenv("MIGRATION_DATABASE_URL", "postgresql+psycopg://postgres:secret@localhost:5432/postgres")
    monkeypatch.setenv("DATABASE_URL", "")
    get_settings.cache_clear()
    get_engine.cache_clear()
    get_session_factory.cache_clear()
    app.dependency_overrides.clear()
    try:
        with pytest.raises(ValueError, match="DATABASE_URL"):
            validate_runtime_database_url()
        with pytest.raises(ValueError, match="DATABASE_URL"):
            build_engine()
        with pytest.raises(ValueError, match="DATABASE_URL"):
            SessionLocal()
        with pytest.raises(ValueError, match="DATABASE_URL"):
            with TestClient(app):
                pass

        monkeypatch.setenv("DATABASE_URL", "not-a-valid-url")
        get_settings.cache_clear()
        with pytest.raises(ArgumentError):
            with TestClient(app):
                pass

        monkeypatch.setenv("APP_ENV", "production")
        monkeypatch.setenv("DATABASE_URL", "sqlite:///careops.db")
        get_settings.cache_clear()
        with pytest.raises(ValueError, match="Production DATABASE_URL"):
            with TestClient(app):
                pass

        monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://careops_app:pw@localhost:5432/careops")
        monkeypatch.setenv("SUPABASE_URL", "https://careops.supabase.co")
        monkeypatch.setenv("SUPABASE_SECRET_KEY", "sb_secret_test")
        monkeypatch.setenv("GEMINI_API_KEY", "gemini-test-key")
        monkeypatch.setenv("CORS_ORIGINS", "https://careops.vercel.app")
        get_settings.cache_clear()
        assert validate_runtime_database_url() == "postgresql+psycopg://careops_app:pw@localhost:5432/careops"
        with TestClient(app) as client:
            assert client is not None
    finally:
        get_settings.cache_clear()
        get_engine.cache_clear()
        get_session_factory.cache_clear()


def test_production_cors_origins_and_optional_regex_parsing():
    cfg = Settings(
        _env_file=None,
        APP_ENV="production",
        CORS_ORIGINS="https://careops-ai.vercel.app, https://portal.northstarmed.org",
        CORS_ORIGIN_REGEX=r"^https://careops-ai-.*\.vercel\.app$",
    )
    assert cfg.CORS_ORIGINS == [
        "https://careops-ai.vercel.app",
        "https://portal.northstarmed.org",
    ]
    assert cfg.cors_origin_regex_or_none == r"^https://careops-ai-.*\.vercel\.app$"

    empty_regex_cfg = Settings(_env_file=None, CORS_ORIGIN_REGEX="   ")
    assert empty_regex_cfg.cors_origin_regex_or_none is None


def test_production_runtime_configuration_fails_closed_for_missing_critical_services():
    incomplete = Settings(
        _env_file=None,
        APP_ENV="production",
        DATABASE_URL="postgresql+psycopg://careops_app:pw@db.example/careops",
        CORS_ORIGINS="*",
        GEMINI_API_KEY="",
    )
    with pytest.raises(ValueError, match="Production configuration is incomplete"):
        incomplete.validate_production_runtime()

    complete = Settings(
        _env_file=None,
        APP_ENV="production",
        DATABASE_URL="postgresql+psycopg://careops_app:pw@db.example/careops",
        SUPABASE_URL="https://careops.supabase.co",
        SUPABASE_SECRET_KEY="sb_secret_test",
        GEMINI_API_KEY="gemini-test-key",
        CORS_ORIGINS="https://careops.vercel.app",
        CORS_ORIGIN_REGEX=r"^https://careops-ai-.*\.vercel\.app$",
    )
    complete.validate_production_runtime()


def test_production_health_fails_when_checkpoint_schema_is_missing(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    get_settings.cache_clear()

    class MissingCheckpointSession:
        def execute(self, statement):
            if "checkpoint_migrations" in str(statement):
                raise SQLAlchemyError("relation does not exist")
            return None

    try:
        with pytest.raises(ExternalServiceUnavailableError, match="Workflow persistence"):
            health_check(MissingCheckpointSession())  # type: ignore[arg-type]
    finally:
        get_settings.cache_clear()

from collections.abc import Generator
from functools import lru_cache
from uuid import UUID

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.engine.url import make_url
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.core.db_base import NAMING_CONVENTION, Base

__all__ = [
    "NAMING_CONVENTION",
    "Base",
    "validate_runtime_database_url",
    "build_engine",
    "get_engine",
    "get_session_factory",
    "SessionLocal",
    "set_rls_user_context",
    "set_rls_tenant_context",
    "get_db",
]


def validate_runtime_database_url(database_url: str | None = None) -> str:
    """Require an explicit, parseable runtime DATABASE_URL; never fall back to MIGRATION_DATABASE_URL."""
    settings = get_settings()
    raw = settings.DATABASE_URL if database_url is None else database_url
    url = raw.strip()
    if not url:
        raise ValueError(
            "DATABASE_URL must be set to a valid runtime PostgreSQL URL "
            "(fallback to MIGRATION_DATABASE_URL is disabled)."
        )
    parsed = make_url(url)
    if settings.APP_ENV.strip().lower() == "production" and parsed.drivername not in {
        "postgresql",
        "postgresql+psycopg",
    }:
        raise ValueError("Production DATABASE_URL must use PostgreSQL with the psycopg driver.")
    return url


def build_engine(database_url: str | None = None, **kwargs: object) -> Engine:
    url = validate_runtime_database_url(database_url)
    return create_engine(
        url,
        pool_pre_ping=True,
        future=True,
        **kwargs,
    )


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    """Lazily create and cache the runtime SQLAlchemy engine from DATABASE_URL."""
    return build_engine()


@lru_cache(maxsize=1)
def get_session_factory() -> sessionmaker[Session]:
    """Lazily create and cache the runtime sessionmaker."""
    return sessionmaker(
        bind=get_engine(),
        class_=Session,
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
    )


def SessionLocal() -> Session:
    """Create a runtime SQLAlchemy Session bound to DATABASE_URL."""
    return get_session_factory()()


def _is_postgres(db: Session) -> bool:
    if not hasattr(db, "get_bind"):
        return True
    bind = db.get_bind()
    return bind is not None and bind.dialect.name == "postgresql"


def set_rls_user_context(db: Session, user_id: UUID) -> None:
    """Bind transaction-local user identity for RLS lookup of memberships."""
    if not _is_postgres(db):
        return
    db.execute(
        text("SELECT set_config('app.current_user_id', :user_id, true)"),
        {"user_id": str(user_id)},
    )


def set_rls_tenant_context(db: Session, organization_id: UUID, user_id: UUID) -> None:
    """Bind transaction-local organization and user context for PostgreSQL RLS.

    Uses PostgreSQL `set_config(..., is_local=true)` (equivalent to `SET LOCAL`),
    so values are strictly scoped to the current transaction and cleared automatically
    upon COMMIT or ROLLBACK before the pooled connection is reused.
    """
    if not _is_postgres(db):
        return
    db.execute(
        text(
            "SELECT set_config('app.current_org_id', :org_id, true), "
            "set_config('app.current_user_id', :user_id, true)"
        ),
        {"org_id": str(organization_id), "user_id": str(user_id)},
    )


def get_db() -> Generator[Session, None, None]:
    """Provide a transactional SQLAlchemy session that rolls back on exit."""
    db = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        if db.in_transaction():
            db.rollback()
        db.close()

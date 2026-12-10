import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.v1.router import v1_router
from app.agents.orchestrator.graph import REQUIRED_CHECKPOINT_MIGRATION_VERSION
from app.core.config import get_settings
from app.core.database import get_db, validate_runtime_database_url
from app.core.errors import CareOpsError, ExternalServiceUnavailableError, careops_error_handler
from app.core.permissions import require_permission
from app.core.security import RequestContext

logger = logging.getLogger("careops.api")
settings = get_settings()


@asynccontextmanager
async def lifespan(fastapi_app: FastAPI):
    """Ensure normal application startup requires a valid runtime DATABASE_URL."""
    runtime_settings = get_settings()
    if get_db not in fastapi_app.dependency_overrides:
        validate_runtime_database_url()
    runtime_settings.validate_production_runtime()
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)
app.add_exception_handler(CareOpsError, careops_error_handler)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Log safe request context server-side and never expose stack traces to API callers."""
    logger.exception(
        "Unhandled error during %s %s (%s)",
        request.method,
        request.url.path,
        type(exc).__name__,
    )
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": {
                "code": "internal_server_error",
                "message": "An unexpected internal error occurred.",
                "details": {},
            }
        },
    )


app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_origin_regex=settings.cors_origin_regex_or_none,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(v1_router)


@app.get("/api/v1/health", tags=["system"])
def health_check(db: Session = Depends(get_db)) -> dict[str, object]:
    """Verify API and database connectivity plus server-side configuration readiness."""
    db.execute(text("SELECT 1"))
    runtime_settings = get_settings()
    workflow_checkpointer = "not_checked"
    if runtime_settings.APP_ENV.strip().lower() == "production":
        try:
            # Read-only readiness check; schema creation belongs to the privileged
            # Alembic migration process, never to the web runtime.
            checkpoint_version = db.execute(
                text("SELECT max(v) FROM checkpoint_migrations")
            ).scalar_one_or_none()
            if checkpoint_version is None or int(checkpoint_version) < REQUIRED_CHECKPOINT_MIGRATION_VERSION:
                raise SQLAlchemyError("checkpoint schema migration version is incomplete")
            workflow_checkpointer = "ready"
        except SQLAlchemyError as exc:
            raise ExternalServiceUnavailableError(
                "Workflow persistence is not ready; apply the checkpoint schema migration."
            ) from exc
    return {
        "status": "ok",
        "database": "connected",
        "workflow_checkpointer": workflow_checkpointer,
        "gemini_configured": runtime_settings.gemini_configured,
        "supabase_storage_configured": runtime_settings.supabase_storage_configured,
    }


@app.get("/api/v1/auth/me", tags=["auth"])
def auth_me(ctx: RequestContext = Depends(require_permission("org:read"))) -> dict[str, object]:
    """Return the authenticated staff member's verified profile, org, and RBAC permissions."""
    return {
        "user_id": str(ctx.user_id),
        "email": ctx.email,
        "full_name": ctx.full_name,
        "organization_id": str(ctx.organization_id),
        "organization_name": ctx.organization_name,
        "role": ctx.role,
        "department": ctx.department,
        "permissions": sorted(ctx.permissions),
    }

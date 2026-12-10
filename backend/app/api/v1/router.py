from fastapi import APIRouter

from app.api.v1 import (
    agents,
    analytics,
    appointments,
    approvals,
    audit_logs,
    documents,
    enquiries,
    integrations,
    settings,
    tasks,
    workflows,
)

v1_router = APIRouter(prefix="/api/v1")
v1_router.include_router(agents.router)
v1_router.include_router(workflows.router)
v1_router.include_router(approvals.router)
v1_router.include_router(appointments.router)
v1_router.include_router(enquiries.router)
v1_router.include_router(documents.router)
v1_router.include_router(tasks.router)
v1_router.include_router(analytics.router)
v1_router.include_router(audit_logs.router)
v1_router.include_router(integrations.router)
v1_router.include_router(settings.router)

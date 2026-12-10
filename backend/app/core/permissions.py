from collections.abc import Callable

from fastapi import Depends, HTTPException, status

ROLE_PERMISSIONS: dict[str, set[str]] = {
    "admin": {
        "org:read",
        "org:manage",
        "agents:read",
        "agents:manage",
        "workflows:read",
        "workflows:run",
        "workflows:cancel",
        "approvals:read",
        "approvals:decide",
        "appointments:read",
        "appointments:create",
        "appointments:confirm",
        "enquiries:read",
        "enquiries:create",
        "enquiries:reply",
        "enquiries:escalate",
        "documents:read",
        "documents:upload",
        "documents:verify",
        "tasks:read",
        "tasks:create",
        "tasks:update_status",
        "audit:read",
        "analytics:read",
        "integrations:read",
        "settings:read",
        "settings:update",
    },
    "operations_manager": {
        "org:read",
        "agents:read",
        "agents:manage",
        "workflows:read",
        "workflows:run",
        "workflows:cancel",
        "approvals:read",
        "approvals:decide",
        "appointments:read",
        "appointments:create",
        "appointments:confirm",
        "enquiries:read",
        "enquiries:create",
        "enquiries:reply",
        "enquiries:escalate",
        "documents:read",
        "documents:upload",
        "documents:verify",
        "tasks:read",
        "tasks:create",
        "tasks:update_status",
        "audit:read",
        "analytics:read",
        "integrations:read",
        "settings:read",
    },
    "reception_coordinator": {
        "org:read",
        "agents:read",
        "workflows:read",
        "workflows:run",
        "approvals:read",
        "approvals:decide",
        "appointments:read",
        "appointments:create",
        "appointments:confirm",
        "enquiries:read",
        "enquiries:create",
        "enquiries:reply",
        "enquiries:escalate",
        "documents:read",
        "documents:upload",
        "documents:verify",
        "tasks:read",
        "tasks:create",
        "tasks:update_status",
        "audit:read",
        "analytics:read",
    },
    "billing_supervisor": {
        "org:read",
        "agents:read",
        "workflows:read",
        "approvals:read",
        "approvals:decide",
        "documents:read",
        "tasks:read",
        "tasks:create",
        "tasks:update_status",
        "audit:read",
        "analytics:read",
    },
    "clinician_reviewer": {
        "org:read",
        "agents:read",
        "workflows:read",
        "approvals:read",
        "appointments:read",
        "enquiries:read",
        "enquiries:escalate",
        "documents:read",
        "tasks:read",
        "audit:read",
    },
}


def permissions_for_role(role: str) -> frozenset[str]:
    return frozenset(ROLE_PERMISSIONS.get(role, set()))


def require_permission(permission: str) -> Callable[..., object]:
    """Dependency factory enforcing RBAC permission on the authenticated RequestContext."""
    from app.core.security import RequestContext, get_current_context

    def _checker(ctx: RequestContext = Depends(get_current_context)) -> RequestContext:
        if permission not in ctx.permissions:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Missing required permission: {permission}",
            )
        return ctx

    return _checker

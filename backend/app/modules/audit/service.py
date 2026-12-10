from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.governance import AuditLog


def record_audit_event(
    db: Session,
    *,
    organization_id: UUID,
    actor_id: UUID | None,
    actor_type: str,
    actor_label: str,
    action: str,
    target_type: str,
    target_id: str,
    department: str,
    policy_check: str,
    details: str,
    before_state: dict[str, Any] | None = None,
    after_state: dict[str, Any] | None = None,
    workflow_run_id: UUID | None = None,
) -> AuditLog:
    """Append an immutable audit log entry within the active database transaction."""
    entry = AuditLog(
        organization_id=organization_id,
        timestamp=datetime.now(timezone.utc),
        actor_id=actor_id,
        actor_type=actor_type,
        actor_label=actor_label,
        action=action,
        target_type=target_type,
        target_id=target_id,
        department=department,
        policy_check=policy_check,
        details=details,
        before_state=before_state,
        after_state=after_state,
        workflow_run_id=workflow_run_id,
    )
    db.add(entry)
    db.flush()
    return entry


def list_audit_logs(
    db: Session,
    *,
    organization_id: UUID,
    limit: int = 100,
    offset: int = 0,
) -> list[AuditLog]:
    stmt = (
        select(AuditLog)
        .where(AuditLog.organization_id == organization_id)
        .order_by(AuditLog.timestamp.desc())
        .offset(offset)
        .limit(min(limit, 500))
    )
    return list(db.scalars(stmt).all())

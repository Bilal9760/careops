import hashlib
import json
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, ValidationError
from app.models.governance import IdempotencyRecord


def canonical_sha256(payload: Any) -> str:
    """Compute deterministic SHA-256 over canonical JSON serialization."""
    serialized = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class CachedIdempotencyResult:
    status_code: int
    body: dict[str, Any]


def check_idempotency(
    db: Session,
    *,
    organization_id: UUID,
    endpoint: str,
    idempotency_key: str | None,
    payload: Any,
) -> tuple[CachedIdempotencyResult | None, str]:
    """Verify whether an idempotency key already exists for the given endpoint & payload."""
    req_hash = canonical_sha256(payload)
    if not idempotency_key:
        return None, req_hash
    if len(idempotency_key) > 128:
        raise ValidationError("Idempotency-Key must be 128 characters or fewer.")

    # The read-then-create sequence must be serialized for concurrent retries.
    # A transaction-scoped advisory lock avoids duplicate side effects while
    # keeping the lock independent from business-table row availability. The
    # lock is used only on PostgreSQL; SQLite unit tests and local fixtures do
    # not implement PostgreSQL advisory-lock functions.
    bind = db.get_bind()
    if bind is not None and bind.dialect.name == "postgresql":
        db.execute(
            text("SELECT pg_advisory_xact_lock(hashtext(:lock_key))"),
            {
                "lock_key": f"careops-idempotency:{organization_id}:{endpoint}:{idempotency_key}"
            },
        )

    existing = db.scalar(
        select(IdempotencyRecord).where(
            IdempotencyRecord.organization_id == organization_id,
            IdempotencyRecord.endpoint == endpoint,
            IdempotencyRecord.idempotency_key == idempotency_key,
        )
    )
    if existing is None:
        return None, req_hash

    if existing.request_sha256 != req_hash:
        raise ConflictError(
            "Idempotency-Key was already used with a different request payload.",
            details={"endpoint": endpoint},
        )
    return CachedIdempotencyResult(existing.response_status, existing.response_body), req_hash


def store_idempotency(
    db: Session,
    *,
    organization_id: UUID,
    endpoint: str,
    idempotency_key: str | None,
    request_sha256: str,
    status_code: int,
    response_body: dict[str, Any],
) -> None:
    if not idempotency_key:
        return
    record = IdempotencyRecord(
        organization_id=organization_id,
        endpoint=endpoint,
        idempotency_key=idempotency_key,
        request_sha256=request_sha256,
        response_status=status_code,
        response_body=response_body,
    )
    db.add(record)
    db.flush()

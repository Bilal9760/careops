from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.llm import GeminiClient, get_gemini_client
from app.core.permissions import require_permission
from app.core.security import RequestContext
from app.modules.enquiries.service import (
    create_enquiry,
    escalate_enquiry,
    get_enquiry,
    list_enquiries,
    send_enquiry_reply,
    update_enquiry,
)
from app.schemas.enquiries import (
    EnquiryCreate,
    EnquiryEscalateRequest,
    EnquiryOut,
    EnquiryReplyRequest,
    EnquiryUpdate,
)

router = APIRouter(prefix="/enquiries", tags=["enquiries"])


@router.get("", response_model=list[EnquiryOut])
def get_enquiries_endpoint(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    ctx: RequestContext = Depends(require_permission("enquiries:read")),
    db: Session = Depends(get_db),
) -> list[Any]:
    rows = list_enquiries(db, ctx=ctx)
    return rows[offset : offset + limit]


@router.post("", response_model=EnquiryOut, status_code=status.HTTP_201_CREATED)
def create_enquiry_endpoint(
    payload: EnquiryCreate,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    ctx: RequestContext = Depends(require_permission("enquiries:create")),
    db: Session = Depends(get_db),
    llm: GeminiClient = Depends(get_gemini_client),
) -> Any:
    enq = create_enquiry(
        db,
        ctx=ctx,
        payload=payload,
        idempotency_key=idempotency_key,
        llm_client=llm,
    )
    db.commit()
    return enq


@router.get("/{enquiry_id}", response_model=EnquiryOut)
def get_enquiry_detail_endpoint(
    enquiry_id: UUID,
    ctx: RequestContext = Depends(require_permission("enquiries:read")),
    db: Session = Depends(get_db),
) -> Any:
    return get_enquiry(db, ctx=ctx, enquiry_id=enquiry_id)


@router.patch("/{enquiry_id}", response_model=EnquiryOut)
def update_enquiry_endpoint(
    enquiry_id: UUID,
    payload: EnquiryUpdate,
    ctx: RequestContext = Depends(require_permission("enquiries:reply")),
    db: Session = Depends(get_db),
) -> Any:
    enq = update_enquiry(db, ctx=ctx, enquiry_id=enquiry_id, payload=payload)
    db.commit()
    return enq


@router.post("/{enquiry_id}/reply", response_model=EnquiryOut)
def reply_enquiry_endpoint(
    enquiry_id: UUID,
    payload: EnquiryReplyRequest,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    ctx: RequestContext = Depends(require_permission("enquiries:reply")),
    db: Session = Depends(get_db),
) -> Any:
    enq = send_enquiry_reply(
        db,
        ctx=ctx,
        enquiry_id=enquiry_id,
        payload=payload,
        idempotency_key=idempotency_key,
    )
    db.commit()
    return enq


@router.post("/{enquiry_id}/escalate", response_model=EnquiryOut)
def escalate_enquiry_endpoint(
    enquiry_id: UUID,
    payload: EnquiryEscalateRequest,
    ctx: RequestContext = Depends(require_permission("enquiries:escalate")),
    db: Session = Depends(get_db),
) -> Any:
    enq = escalate_enquiry(db, ctx=ctx, enquiry_id=enquiry_id, payload=payload)
    db.commit()
    return enq

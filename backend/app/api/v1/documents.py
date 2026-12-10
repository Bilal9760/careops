from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.llm import GeminiClient, get_gemini_client
from app.core.permissions import require_permission
from app.core.security import RequestContext
from app.core.storage import DocumentStorageBackend, get_storage_backend
from app.modules.documents.service import (
    get_document,
    list_documents,
    upload_and_process_document,
    verify_document,
)
from app.schemas.documents import DocumentCategory, DocumentOut, DocumentVerifyRequest

router = APIRouter(prefix="/documents", tags=["documents"])


@router.get("", response_model=list[DocumentOut])
def get_documents_endpoint(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    ctx: RequestContext = Depends(require_permission("documents:read")),
    db: Session = Depends(get_db),
) -> list[Any]:
    rows = list_documents(db, ctx=ctx)
    return rows[offset : offset + limit]


@router.post("/upload", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
async def upload_document_endpoint(
    file: UploadFile = File(...),
    document_type: DocumentCategory = Form(...),
    department: str = Form(..., min_length=2, max_length=120),
    patient_id: UUID | None = Form(default=None),
    ctx: RequestContext = Depends(require_permission("documents:upload")),
    db: Session = Depends(get_db),
    storage: DocumentStorageBackend = Depends(get_storage_backend),
    llm: GeminiClient = Depends(get_gemini_client),
) -> Any:
    # Bound the read before handing bytes to the extractor/storage client. The service
    # performs the authoritative size check; reading one extra byte lets it reject an
    # oversized upload without ever buffering an unbounded request body in memory.
    content = await file.read(get_settings().MAX_DOCUMENT_BYTES + 1)
    doc = upload_and_process_document(
        db,
        ctx=ctx,
        file_name=file.filename or "upload.pdf",
        mime_type=file.content_type or "application/octet-stream",
        content=content,
        document_type=document_type,
        department=department,
        patient_id=patient_id,
        storage_client=storage,
        llm_client=llm,
    )
    db.commit()
    return doc


@router.get("/{document_id}", response_model=DocumentOut)
def get_document_detail_endpoint(
    document_id: UUID,
    ctx: RequestContext = Depends(require_permission("documents:read")),
    db: Session = Depends(get_db),
) -> Any:
    return get_document(db, ctx=ctx, document_id=document_id)


@router.patch("/{document_id}/verify", response_model=DocumentOut)
def verify_document_endpoint(
    document_id: UUID,
    payload: DocumentVerifyRequest,
    ctx: RequestContext = Depends(require_permission("documents:verify")),
    db: Session = Depends(get_db),
) -> Any:
    doc = verify_document(db, ctx=ctx, document_id=document_id, payload=payload)
    db.commit()
    return doc

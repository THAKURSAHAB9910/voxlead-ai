from __future__ import annotations

import asyncio
import uuid
from pathlib import Path
from typing import Annotated, List, Optional

import structlog
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.dependencies import get_current_active_user
from app.models.document import Document, DocumentChunk, DocumentStatus
from app.models.organization import User
from app.services.rag_service import rag_service, UPLOAD_DIR
from pydantic import BaseModel

log = structlog.get_logger()

router = APIRouter(prefix="/knowledge", tags=["knowledge"])

ALLOWED_TYPES = {"application/pdf", "text/plain", "text/csv"}
ALLOWED_EXTENSIONS = {".pdf", ".txt", ".csv"}
MAX_FILE_SIZE = 50 * 1024 * 1024  # 50MB


class DocumentResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    filename: str
    file_type: str
    file_size: int
    status: str
    chunk_count: int
    error_message: Optional[str] = None
    created_at: str
    updated_at: str

    model_config = {"from_attributes": True}


class DocumentListResponse(BaseModel):
    items: List[DocumentResponse]
    total: int
    page: int
    per_page: int


class QueryRequest(BaseModel):
    query: str
    top_k: int = 5


class QueryResponse(BaseModel):
    answer: str
    sources: list
    confidence: float


def _doc_to_resp(doc: Document) -> DocumentResponse:
    return DocumentResponse(
        id=doc.id,
        organization_id=doc.organization_id,
        filename=doc.filename,
        file_type=doc.file_type,
        file_size=doc.file_size,
        status=doc.status.value,
        chunk_count=doc.chunk_count,
        error_message=doc.error_message,
        created_at=doc.created_at.isoformat(),
        updated_at=doc.updated_at.isoformat(),
    )


@router.post("/documents", response_model=DocumentResponse, status_code=201)
async def upload_document(
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: AsyncSession = Depends(get_db),
    file: UploadFile = File(...),
):
    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail=f"Unsupported file type. Allowed: {ALLOWED_EXTENSIONS}")

    content = await file.read()
    if len(content) == 0:
        raise HTTPException(status_code=400, detail="File is empty")
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(status_code=413, detail="File too large (max 50MB)")

    file_type = file.content_type or ("application/pdf" if ext == ".pdf" else "text/plain")

    # Save file
    upload_path = UPLOAD_DIR / str(current_user.organization_id)
    upload_path.mkdir(parents=True, exist_ok=True)
    doc_id = uuid.uuid4()
    file_path = upload_path / f"{doc_id}{ext}"
    file_path.write_bytes(content)

    # Create DB record
    doc = Document(
        id=doc_id,
        organization_id=current_user.organization_id,
        filename=file.filename,
        file_type=file_type,
        file_size=len(content),
        status=DocumentStatus.processing,
    )
    db.add(doc)
    await db.commit()
    await db.refresh(doc)

    # Background processing
    asyncio.create_task(
        rag_service.process_document(db, doc_id, current_user.organization_id, str(file_path), file_type)
    )

    return _doc_to_resp(doc)


@router.get("/documents", response_model=DocumentListResponse)
async def list_documents(
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: AsyncSession = Depends(get_db),
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
):
    from sqlalchemy import func
    total_res = await db.execute(
        select(func.count(Document.id)).where(Document.organization_id == current_user.organization_id)
    )
    total = total_res.scalar_one()
    result = await db.execute(
        select(Document)
        .where(Document.organization_id == current_user.organization_id)
        .order_by(Document.created_at.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
    )
    docs = result.scalars().all()
    return DocumentListResponse(items=[_doc_to_resp(d) for d in docs], total=total, page=page, per_page=per_page)


@router.get("/documents/{doc_id}", response_model=DocumentResponse)
async def get_document(
    doc_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Document).where(Document.id == doc_id, Document.organization_id == current_user.organization_id)
    )
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    return _doc_to_resp(doc)


@router.delete("/documents/{doc_id}", status_code=204)
async def delete_document(
    doc_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Document).where(Document.id == doc_id, Document.organization_id == current_user.organization_id)
    )
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    await rag_service.delete_document_chunks(str(current_user.organization_id), str(doc_id))
    await db.execute(delete(DocumentChunk).where(DocumentChunk.document_id == doc_id))
    await db.delete(doc)
    await db.commit()


@router.post("/reindex/{doc_id}", response_model=DocumentResponse)
async def reindex_document(
    doc_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Document).where(Document.id == doc_id, Document.organization_id == current_user.organization_id)
    )
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    ext = Path(doc.filename).suffix.lower()
    file_path = UPLOAD_DIR / str(current_user.organization_id) / f"{doc_id}{ext}"
    if not file_path.exists():
        raise HTTPException(status_code=400, detail="Original file not available for reindexing")

    # Delete old chunks
    await rag_service.delete_document_chunks(str(current_user.organization_id), str(doc_id))
    await db.execute(delete(DocumentChunk).where(DocumentChunk.document_id == doc_id))
    doc.status = DocumentStatus.processing
    doc.chunk_count = 0
    doc.error_message = None
    await db.commit()
    await db.refresh(doc)

    asyncio.create_task(
        rag_service.process_document(db, doc_id, current_user.organization_id, str(file_path), doc.file_type)
    )
    return _doc_to_resp(doc)


@router.post("/query", response_model=QueryResponse)
async def query_knowledge_base(
    body: QueryRequest,
    current_user: Annotated[User, Depends(get_current_active_user)],
):
    if not body.query.strip():
        raise HTTPException(status_code=400, detail="Query cannot be empty")
    top_k = max(1, min(body.top_k, 10))
    chunks = await rag_service.retrieve_relevant_chunks(str(current_user.organization_id), body.query, top_k)
    result = await rag_service.generate_answer(body.query, chunks, str(current_user.organization_id))
    return QueryResponse(**result)

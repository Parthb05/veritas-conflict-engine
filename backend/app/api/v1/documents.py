"""Document upload, listing, and deletion endpoints."""

import uuid
from datetime import date, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Document
from app.db.session import get_db_session
from app.services.embeddings import EmbeddingProvider, get_embedding_provider
from app.services.ingestion import MAX_UPLOAD_BYTES, ingest_document
from app.services.parser import DocumentParseError

router = APIRouter(prefix="/documents", tags=["documents"])

SourceType = Literal["policy", "report", "filing", "memo", "other"]


class DocumentSummary(BaseModel):
    """Serialized indexed document metadata."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    filename: str
    source_type: str
    published_date: date | None
    authority_tier: int
    file_hash: str
    chunk_count: int
    status: str
    created_at: datetime


class DocumentUploadResponse(BaseModel):
    """Response returned after document ingestion or SHA-256 deduplication."""

    deduplicated: bool
    document: DocumentSummary


@router.post(
    "",
    response_model=DocumentUploadResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload and index a PDF, Markdown, or TXT document",
)
async def upload_document(
    response: Response,
    file: Annotated[UploadFile, File(...)],
    title: Annotated[str | None, Form()] = None,
    source_type: Annotated[SourceType, Form()] = "other",
    published_date: Annotated[date | None, Form()] = None,
    authority_tier: Annotated[int, Form(ge=1, le=5)] = 3,
    session: AsyncSession = Depends(get_db_session),  # noqa: B008
    embedder: EmbeddingProvider = Depends(get_embedding_provider),  # noqa: B008
) -> DocumentUploadResponse:
    """Ingest a document with SHA-256 deduplication, page provenance, and ONNX indexing."""
    filename = file.filename or "untitled.txt"
    data = await file.read()
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"File exceeds {MAX_UPLOAD_BYTES // (1024 * 1024)} MB limit.",
        )

    try:
        result = await ingest_document(
            session=session,
            embedder=embedder,
            filename=filename,
            data=data,
            title=title,
            source_type=source_type,
            published_date=published_date,
            authority_tier=authority_tier,
        )
    except DocumentParseError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    if result.deduplicated:
        response.status_code = status.HTTP_200_OK

    return DocumentUploadResponse(
        deduplicated=result.deduplicated,
        document=DocumentSummary.model_validate(result.document),
    )


@router.get(
    "",
    response_model=list[DocumentSummary],
    summary="List all indexed source documents",
)
async def list_documents(
    session: AsyncSession = Depends(get_db_session),  # noqa: B008
) -> list[DocumentSummary]:
    """Return indexed documents ordered newest-first."""
    stmt = select(Document).order_by(Document.created_at.desc())
    rows = (await session.execute(stmt)).scalars().all()
    return [DocumentSummary.model_validate(doc) for doc in rows]


@router.delete(
    "/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a document and cascade its indexed chunks",
)
async def delete_document(
    document_id: uuid.UUID,
    session: AsyncSession = Depends(get_db_session),  # noqa: B008
) -> None:
    """Delete a document record and its cascaded chunks."""
    doc = await session.get(Document, document_id)
    if doc is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document '{document_id}' not found.",
        )
    await session.delete(doc)
    await session.commit()

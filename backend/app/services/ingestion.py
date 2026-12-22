"""Document ingestion pipeline with SHA-256 deduplication and atomic persistence."""

import hashlib
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Chunk, Document
from app.services.chunker import chunk_segments
from app.services.embeddings import EmbeddingProvider
from app.services.parser import parse_document

MAX_UPLOAD_BYTES = 15 * 1024 * 1024  # 15 MB


@dataclass(frozen=True)
class IngestionResult:
    """Outcome of an ingestion request, indicating whether deduplication triggered."""

    document: Document
    deduplicated: bool


def compute_sha256(data: bytes) -> str:
    """Return lowercase hex SHA-256 digest of raw file bytes."""
    return hashlib.sha256(data).hexdigest()


async def ingest_document(
    *,
    session: AsyncSession,
    embedder: EmbeddingProvider,
    filename: str,
    data: bytes,
    title: str | None = None,
    source_type: str = "other",
    published_date: date | None = None,
    authority_tier: int = 3,
) -> IngestionResult:
    """Parse, chunk, embed, and atomically persist a document unless already indexed."""
    file_hash = compute_sha256(data)

    existing_stmt = select(Document).where(Document.file_hash == file_hash)
    existing = (await session.execute(existing_stmt)).scalar_one_or_none()
    if existing is not None:
        return IngestionResult(document=existing, deduplicated=True)

    segments = parse_document(filename=filename, data=data)
    text_chunks = chunk_segments(segments)
    vectors = await embedder.embed_texts([c.content for c in text_chunks])

    resolved_title = (title or "").strip() or Path(filename).stem
    doc = Document(
        title=resolved_title,
        filename=filename,
        source_type=source_type,
        published_date=published_date,
        authority_tier=authority_tier,
        file_hash=file_hash,
        chunk_count=len(text_chunks),
        status="indexed",
    )
    session.add(doc)
    await session.flush()

    chunk_rows = [
        Chunk(
            document_id=doc.id,
            chunk_index=chunk.chunk_index,
            page_num=chunk.page_num,
            section_heading=chunk.section_heading,
            content=chunk.content,
            embedding=vector,
        )
        for chunk, vector in zip(text_chunks, vectors, strict=True)
    ]
    session.add_all(chunk_rows)
    await session.commit()
    await session.refresh(doc)

    return IngestionResult(document=doc, deduplicated=False)

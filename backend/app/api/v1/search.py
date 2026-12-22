"""Hybrid RRF search endpoint."""

import uuid
from datetime import date

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db_session
from app.services.embeddings import EmbeddingProvider, get_embedding_provider
from app.services.retrieval import hybrid_search

router = APIRouter(prefix="/search", tags=["search"])


class HybridSearchRequest(BaseModel):
    """Input parameters for hybrid lexical + vector search."""

    query: str = Field(min_length=2, max_length=1000)
    top_k: int = Field(default=12, ge=1, le=50)


class SearchHit(BaseModel):
    """Single retrieved chunk with RRF, lexical, vector, and provenance fields."""

    chunk_id: uuid.UUID
    document_id: uuid.UUID
    document_title: str
    filename: str
    source_type: str
    published_date: date | None
    authority_tier: int
    chunk_index: int
    page_num: int | None
    section_heading: str | None
    content: str
    vector_rank: int | None
    lexical_rank: int | None
    vector_similarity: float | None
    lexical_score: float | None
    rrf_score: float


class HybridSearchResponse(BaseModel):
    """Hybrid search payload with RRF metadata and execution latency."""

    query: str
    rrf_k: int
    latency_ms: float
    total_hits: int
    results: list[SearchHit]


@router.post(
    "",
    response_model=HybridSearchResponse,
    summary="Run SQL-native Reciprocal Rank Fusion hybrid search",
)
async def search_chunks(
    payload: HybridSearchRequest,
    session: AsyncSession = Depends(get_db_session),  # noqa: B008
    embedder: EmbeddingProvider = Depends(get_embedding_provider),  # noqa: B008
) -> HybridSearchResponse:
    """Fuse PostgreSQL tsvector FTS and pgvector HNSW ranks via SQL CTE RRF."""
    data = await hybrid_search(
        session=session,
        embedder=embedder,
        query=payload.query,
        top_k=payload.top_k,
    )
    return HybridSearchResponse(
        query=data.query,
        rrf_k=data.rrf_k,
        latency_ms=data.latency_ms,
        total_hits=len(data.results),
        results=[
            SearchHit(
                chunk_id=item.chunk_id,
                document_id=item.document_id,
                document_title=item.document_title,
                filename=item.filename,
                source_type=item.source_type,
                published_date=item.published_date,
                authority_tier=item.authority_tier,
                chunk_index=item.chunk_index,
                page_num=item.page_num,
                section_heading=item.section_heading,
                content=item.content,
                vector_rank=item.vector_rank,
                lexical_rank=item.lexical_rank,
                vector_similarity=item.vector_similarity,
                lexical_score=item.lexical_score,
                rrf_score=item.rrf_score,
            )
            for item in data.results
        ],
    )

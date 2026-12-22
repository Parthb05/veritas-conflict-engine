"""SQL-native Hybrid Reciprocal Rank Fusion (RRF) retriever."""

import time
import uuid
from dataclasses import dataclass
from datetime import date

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.services.embeddings import EmbeddingProvider

_HYBRID_RRF_SQL = text("""
WITH vector_ranked AS (
    SELECT
        c.id AS chunk_id,
        ROW_NUMBER() OVER (
            ORDER BY c.embedding <=> CAST(:query_vec AS vector)
        ) AS vec_rank,
        (1.0 - (c.embedding <=> CAST(:query_vec AS vector))) AS vector_similarity
    FROM chunks c
    ORDER BY c.embedding <=> CAST(:query_vec AS vector)
    LIMIT :candidate_limit
),
lexical_ranked AS (
    SELECT
        c.id AS chunk_id,
        ROW_NUMBER() OVER (
            ORDER BY ts_rank_cd(
                c.search_vector,
                websearch_to_tsquery('english', :query_text)
            ) DESC
        ) AS lex_rank,
        ts_rank_cd(
            c.search_vector,
            websearch_to_tsquery('english', :query_text)
        ) AS lexical_score
    FROM chunks c
    WHERE c.search_vector @@ websearch_to_tsquery('english', :query_text)
    ORDER BY lexical_score DESC
    LIMIT :candidate_limit
),
fused AS (
    SELECT
        COALESCE(v.chunk_id, l.chunk_id) AS chunk_id,
        v.vec_rank,
        l.lex_rank,
        v.vector_similarity,
        l.lexical_score,
        (
            COALESCE(1.0 / (:rrf_k + v.vec_rank), 0.0)
            + COALESCE(1.0 / (:rrf_k + l.lex_rank), 0.0)
        ) AS rrf_score
    FROM vector_ranked v
    FULL OUTER JOIN lexical_ranked l ON v.chunk_id = l.chunk_id
)
SELECT
    f.chunk_id,
    d.id AS document_id,
    d.title AS document_title,
    d.filename,
    d.source_type,
    d.published_date,
    d.authority_tier,
    c.chunk_index,
    c.page_num,
    c.section_heading,
    c.content,
    f.vec_rank,
    f.lex_rank,
    f.vector_similarity,
    f.lexical_score,
    f.rrf_score
FROM fused f
JOIN chunks c ON c.id = f.chunk_id
JOIN documents d ON d.id = c.document_id
ORDER BY f.rrf_score DESC, f.vec_rank ASC NULLS LAST
LIMIT :top_k
""")


@dataclass(frozen=True)
class RetrievedChunk:
    """Single retrieved chunk with fused RRF score and document provenance."""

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


@dataclass(frozen=True)
class HybridSearchResponseData:
    """Complete hybrid search result set with latency telemetry."""

    query: str
    rrf_k: int
    latency_ms: float
    results: list[RetrievedChunk]


def _format_pgvector(vec: list[float]) -> str:
    return "[" + ",".join(f"{v:.8f}" for v in vec) + "]"


async def hybrid_search(
    *,
    session: AsyncSession,
    embedder: EmbeddingProvider,
    query: str,
    top_k: int | None = None,
    rrf_k: int | None = None,
) -> HybridSearchResponseData:
    """Execute single-CTE SQL Reciprocal Rank Fusion across vector and FTS ranks."""
    settings = get_settings()
    resolved_top_k = top_k or settings.hybrid_top_k
    resolved_rrf_k = rrf_k or settings.hybrid_rrf_k
    candidate_limit = max(resolved_top_k * 4, 40)

    started = time.perf_counter()
    query_vec = await embedder.embed_query(query)
    vec_literal = _format_pgvector(query_vec)

    rows = (
        await session.execute(
            _HYBRID_RRF_SQL,
            {
                "query_vec": vec_literal,
                "query_text": query,
                "candidate_limit": candidate_limit,
                "rrf_k": resolved_rrf_k,
                "top_k": resolved_top_k,
            },
        )
    ).mappings().all()

    latency_ms = round((time.perf_counter() - started) * 1000.0, 2)

    results = [
        RetrievedChunk(
            chunk_id=row["chunk_id"],
            document_id=row["document_id"],
            document_title=row["document_title"],
            filename=row["filename"],
            source_type=row["source_type"],
            published_date=row["published_date"],
            authority_tier=row["authority_tier"],
            chunk_index=row["chunk_index"],
            page_num=row["page_num"],
            section_heading=row["section_heading"],
            content=row["content"],
            vector_rank=row["vec_rank"],
            lexical_rank=row["lex_rank"],
            vector_similarity=(
                round(float(row["vector_similarity"]), 4)
                if row["vector_similarity"] is not None
                else None
            ),
            lexical_score=(
                round(float(row["lexical_score"]), 4)
                if row["lexical_score"] is not None
                else None
            ),
            rrf_score=round(float(row["rrf_score"]), 6),
        )
        for row in rows
    ]

    return HybridSearchResponseData(
        query=query,
        rrf_k=resolved_rrf_k,
        latency_ms=latency_ms,
        results=results,
    )

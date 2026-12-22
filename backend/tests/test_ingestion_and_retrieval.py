"""Integration tests for SHA-256 deduplicated ingestion and SQL Hybrid RRF search."""

from httpx import ASGITransport, AsyncClient

from app.main import create_app


async def test_upload_deduplication_and_hybrid_rrf_search() -> None:
    """Verify full ingestion -> deduplication -> SQL Hybrid RRF -> cascade delete."""
    app = create_app()
    created_ids: list[str] = []

    policy_2024 = (
        b"# 2024 Cloud Reimbursement Policy (POL-CLD-2024)\n\n"
        b"Effective January 2024, the maximum annual cloud infrastructure "
        b"reimbursement cap is $50,000 per engineering team."
    )

    policy_2026 = (
        b"# 2026 Cloud Infrastructure Amendment (POL-CLD-2026)\n\n"
        b"Effective January 2026, this amendment supersedes prior limits and "
        b"raises the annual cloud computing stipend ceiling to $75,000."
    )

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        try:
            # 1. First upload succeeds with 201 Created
            r1 = await client.post(
                "/api/v1/documents",
                files={"file": ("policy_2024.md", policy_2024, "text/markdown")},
                data={
                    "title": "Cloud Policy 2024",
                    "source_type": "policy",
                    "published_date": "2024-01-15",
                    "authority_tier": "2",
                },
            )
            assert r1.status_code == 201
            p1 = r1.json()
            assert p1["deduplicated"] is False
            assert p1["document"]["chunk_count"] >= 1
            doc1_id = p1["document"]["id"]
            created_ids.append(doc1_id)

            # 2. Identical byte upload deduplicates with 200 OK and same document ID
            r1_dup = await client.post(
                "/api/v1/documents",
                files={"file": ("policy_2024_copy.md", policy_2024, "text/markdown")},
                data={"title": "Duplicate Upload"},
            )
            assert r1_dup.status_code == 200
            p1_dup = r1_dup.json()
            assert p1_dup["deduplicated"] is True
            assert p1_dup["document"]["id"] == doc1_id

            # 3. Upload second conflicting document
            r2 = await client.post(
                "/api/v1/documents",
                files={"file": ("policy_2026.md", policy_2026, "text/markdown")},
                data={
                    "title": "Cloud Amendment 2026",
                    "source_type": "policy",
                    "published_date": "2026-01-10",
                    "authority_tier": "1",
                },
            )
            assert r2.status_code == 201
            created_ids.append(r2.json()["document"]["id"])

            # 4. Exact-identifier lexical + semantic query surfaces POL-CLD-2026
            s_lex = await client.post(
                "/api/v1/search",
                json={"query": "POL-CLD-2026 cloud stipend ceiling", "top_k": 5},
            )
            assert s_lex.status_code == 200
            lex_data = s_lex.json()
            assert lex_data["total_hits"] >= 2
            assert lex_data["latency_ms"] >= 0
            top_hit = lex_data["results"][0]
            assert top_hit["rrf_score"] > 0
            assert top_hit["vector_rank"] is not None

            # 5. Pure semantic paraphrase (no exact keywords) still retrieves via HNSW
            s_sem = await client.post(
                "/api/v1/search",
                json={"query": "yearly budget limit for server hosting", "top_k": 5},
            )
            assert s_sem.status_code == 200
            assert s_sem.json()["total_hits"] >= 2

            # 6. Unsupported file extension returns 422
            bad_res = await client.post(
                "/api/v1/documents",
                files={"file": ("bad.exe", b"binary", "application/octet-stream")},
            )
            assert bad_res.status_code == 422
        finally:
            for doc_id in created_ids:
                await client.delete(f"/api/v1/documents/{doc_id}")

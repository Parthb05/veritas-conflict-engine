# Veritas Backend Service

Async FastAPI backend for **Veritas Conflict Engine**, orchestrating SQL-native Hybrid Retrieval (PostgreSQL FTS + `pgvector` RRF), quote-verified atomic claim extraction, similarity-pruned conflict detection, and deterministic citation verification.

## Commands

```bash
uv sync
uv run uvicorn app.main:app --reload --port 8000
uv run ruff check .
uv run pytest -v
```

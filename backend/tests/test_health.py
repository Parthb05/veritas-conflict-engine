"""Tests for FastAPI service metadata and PostgreSQL + pgvector health gates."""

from httpx import ASGITransport, AsyncClient

from app.api.v1.health import get_db_health
from app.db.session import DatabaseHealthStatus
from app.main import create_app


async def test_root_metadata_returns_service_links() -> None:
    app = create_app()
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        response = await client.get("/")

    assert response.status_code == 200
    payload = response.json()
    assert payload["service"] == "veritas-conflict-engine"
    assert payload["health"] == "/api/v1/health"


async def test_live_pgvector_health_check_succeeds() -> None:
    """Integration test against the active PostgreSQL + pgvector instance."""
    app = create_app()
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        response = await client.get("/api/v1/health")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["database"]["connected"] is True
    assert payload["database"]["pgvector_enabled"] is True
    assert payload["database"]["pgvector_version"] is not None


async def test_health_check_returns_503_when_database_degraded() -> None:
    """Unit test verifying 503 degradation contract when DB or pgvector is down."""
    app = create_app()

    async def _mock_degraded_db() -> DatabaseHealthStatus:
        return DatabaseHealthStatus(
            connected=False,
            pgvector_enabled=False,
            pgvector_version=None,
            latency_ms=1.25,
            error="OperationalError",
        )

    app.dependency_overrides[get_db_health] = _mock_degraded_db
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        response = await client.get("/health")

    assert response.status_code == 503
    payload = response.json()
    assert payload["status"] == "degraded"
    assert payload["database"]["error"] == "OperationalError"

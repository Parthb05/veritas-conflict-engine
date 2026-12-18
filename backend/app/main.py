"""FastAPI application entrypoint and lifecycle management."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.api.v1.health import router as root_health_router
from app.api.v1.router import api_v1_router
from app.core.config import get_settings
from app.db.session import engine


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Manage connection pool teardown cleanly on shutdown."""
    yield
    await engine.dispose()


def create_app() -> FastAPI:
    """Construct configured FastAPI application instance."""
    settings = get_settings()
    application = FastAPI(
        title="Veritas Conflict Engine API",
        description=(
            "Multi-Source Epistemic Fact-Conflict Research Engine with SQL-native "
            "Hybrid RRF retrieval, contention clustering, and deterministic provenance."
        ),
        version=__version__,
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.backend_cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    application.include_router(api_v1_router)
    # Also expose top-level `/health` for load balancers and quick CLI probes
    application.include_router(root_health_router)

    @application.get("/", tags=["meta"])
    async def root_metadata() -> dict[str, str]:
        return {
            "service": settings.app_name,
            "version": __version__,
            "docs": "/docs",
            "health": "/api/v1/health",
        }

    return application


app = create_app()

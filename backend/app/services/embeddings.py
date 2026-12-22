"""Local CPU ONNX embedding service backed by FastEmbed."""

import asyncio
from collections.abc import Sequence
from functools import lru_cache
from typing import Protocol

from fastembed import TextEmbedding

from app.core.config import get_settings


class EmbeddingProvider(Protocol):
    """Protocol for text embedding providers (ONNX runtime or test doubles)."""

    async def embed_texts(self, texts: Sequence[str]) -> list[list[float]]:
        """Embed a batch of document passages into normalized dense vectors."""

    async def embed_query(self, query: str) -> list[float]:
        """Embed a single search query or claim into a normalized dense vector."""


class FastEmbedProvider:
    """In-process ONNX Runtime embedder using BAAI/bge-small-en-v1.5 (384-d)."""

    def __init__(self, model_name: str) -> None:
        self._model_name = model_name
        self._model: TextEmbedding | None = None

    def _get_model(self) -> TextEmbedding:
        if self._model is None:
            self._model = TextEmbedding(model_name=self._model_name)
        return self._model

    def _encode_sync(self, texts: list[str]) -> list[list[float]]:
        model = self._get_model()
        return [vec.tolist() for vec in model.embed(texts)]

    async def embed_texts(self, texts: Sequence[str]) -> list[list[float]]:
        items = list(texts)
        if not items:
            return []
        return await asyncio.to_thread(self._encode_sync, items)

    async def embed_query(self, query: str) -> list[float]:
        vectors = await self.embed_texts([query])
        return vectors[0]


@lru_cache
def get_embedding_provider() -> EmbeddingProvider:
    """Return cached singleton ONNX embedding provider."""
    settings = get_settings()
    return FastEmbedProvider(model_name=settings.embedding_model_name)

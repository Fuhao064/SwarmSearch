"""Embedding providers for vector store."""

import asyncio
from abc import ABC, abstractmethod
from typing import List, Optional
import os
import logging

logger = logging.getLogger(__name__)


class EmbeddingProvider(ABC):
    """Abstract base class for embedding providers."""

    @abstractmethod
    async def embed_text(self, text: str) -> List[float]:
        """Embed a single text string into a vector."""
        pass

    @abstractmethod
    async def embed_texts(self, texts: List[str]) -> List[List[float]]:
        """Embed multiple text strings into vectors."""
        pass

    @abstractmethod
    def get_dimension(self) -> int:
        """Get the dimension of the embedding vectors."""
        pass


class LocalEmbeddingProvider(EmbeddingProvider):
    """Local embedding provider using sentence-transformers."""

    def __init__(self, model_name: str = "all-MiniLM-L6-v2"):
        """Initialize local embedding provider."""
        self.model_name = model_name
        self._model = None
        self._dimension = 384  # Default for all-MiniLM-L6-v2

    def _load_model(self):
        """Load the sentence-transformers model (lazy loading)."""
        if self._model is None:
            try:
                from sentence_transformers import SentenceTransformer
                logger.info(f"Loading local embedding model: {self.model_name}")
                self._model = SentenceTransformer(self.model_name)
                # Get dimension by embedding a test string
                test_embedding = self._model.encode(["test"])[0]
                self._dimension = len(test_embedding)
                logger.info(f"Local embedding model loaded, dimension: {self._dimension}")
            except ImportError:
                raise ImportError(
                    "sentence-transformers is required for local embeddings. "
                    "Install it with: pip install sentence-transformers"
                )

    async def embed_text(self, text: str) -> List[float]:
        """Embed a single text string into a vector."""
        return await asyncio.to_thread(self._embed_text_sync, text)

    def _embed_text_sync(self, text: str) -> List[float]:
        """Synchronous embedding."""
        self._load_model()
        embedding = self._model.encode([text])[0]
        return embedding.tolist()

    async def embed_texts(self, texts: List[str]) -> List[List[float]]:
        """Embed multiple text strings into vectors."""
        return await asyncio.to_thread(self._embed_texts_sync, texts)

    def _embed_texts_sync(self, texts: List[str]) -> List[List[float]]:
        """Synchronous embedding of multiple texts."""
        self._load_model()
        embeddings = self._model.encode(texts)
        return [emb.tolist() for emb in embeddings]

    def get_dimension(self) -> int:
        """Get the dimension of the embedding vectors."""
        if self._model is None:
            self._load_model()
        return self._dimension


class LLMEmbeddingProvider(EmbeddingProvider):
    """Embedding provider using LLM provider APIs."""

    def __init__(self, api_key: Optional[str] = None, base_url: Optional[str] = None, model: str = "text-embedding-3-small"):
        """Initialize LLM embedding provider."""
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        self.base_url = base_url or os.getenv("OPENAI_API_BASE")
        self.model = model
        self._client = None
        self._dimension = 1536  # Default for text-embedding-3-small

    def _get_client(self):
        """Get OpenAI-compatible client."""
        if self._client is None:
            try:
                from openai import AsyncOpenAI
                self._client = AsyncOpenAI(
                    api_key=self.api_key,
                    base_url=self.base_url,
                )
            except ImportError:
                raise ImportError(
                    "openai is required for LLM embeddings. "
                    "Install it with: pip install openai"
                )
        return self._client

    async def embed_text(self, text: str) -> List[float]:
        """Embed a single text string into a vector."""
        client = self._get_client()
        response = await client.embeddings.create(
            model=self.model,
            input=text,
        )
        embedding = response.data[0].embedding
        self._dimension = len(embedding)
        return embedding

    async def embed_texts(self, texts: List[str]) -> List[List[float]]:
        """Embed multiple text strings into vectors."""
        client = self._get_client()
        response = await client.embeddings.create(
            model=self.model,
            input=texts,
        )
        embeddings = [item.embedding for item in response.data]
        if embeddings:
            self._dimension = len(embeddings[0])
        return embeddings

    def get_dimension(self) -> int:
        """Get the dimension of the embedding vectors."""
        return self._dimension


def create_embedding_provider(
    provider_type: str = "local",
    model_name: Optional[str] = None,
    api_key: Optional[str] = None,
    base_url: Optional[str] = None,
) -> EmbeddingProvider:
    """
    Factory function to create embedding provider.

    Args:
        provider_type: "local" or "llm"
        model_name: Model name for embedding
        api_key: API key for LLM provider
        base_url: Base URL for LLM provider

    Returns:
        EmbeddingProvider instance
    """
    if provider_type == "local":
        return LocalEmbeddingProvider(model_name or "all-MiniLM-L6-v2")
    elif provider_type == "llm":
        return LLMEmbeddingProvider(
            api_key=api_key,
            base_url=base_url,
            model=model_name or "text-embedding-3-small",
        )
    else:
        raise ValueError(f"Unknown provider type: {provider_type}")

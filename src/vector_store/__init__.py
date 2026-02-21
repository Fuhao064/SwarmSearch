"""Vector store module for SwarmSearch."""

from .models import ResearchRecord, VectorSearchResult
from .base import VectorStore
from .chroma_store import ChromaDBStore
from .embeddings import (
    EmbeddingProvider,
    LocalEmbeddingProvider,
    LLMEmbeddingProvider,
    create_embedding_provider,
)

__all__ = [
    "ResearchRecord",
    "VectorSearchResult",
    "VectorStore",
    "ChromaDBStore",
    "EmbeddingProvider",
    "LocalEmbeddingProvider",
    "LLMEmbeddingProvider",
    "create_embedding_provider",
]

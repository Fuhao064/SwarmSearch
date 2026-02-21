"""ChromaDB vector store implementation."""

import asyncio
import os
import logging
from typing import List, Optional, Dict, Any

from .base import VectorStore
from .models import ResearchRecord, VectorSearchResult
from .embeddings import EmbeddingProvider, create_embedding_provider
from config.settings import VectorStoreConfig

logger = logging.getLogger(__name__)


class ChromaDBStore(VectorStore):
    """ChromaDB implementation of VectorStore."""

    def __init__(
        self,
        config: Optional[VectorStoreConfig] = None,
        embedding_provider: Optional[EmbeddingProvider] = None,
    ):
        """Initialize ChromaDB store."""
        self.config = config or VectorStoreConfig()
        self._embedding_provider = embedding_provider
        self._client = None
        self._collection = None
        self._initialized = False

    async def initialize(self) -> None:
        """Initialize the ChromaDB connection and collection."""
        if self._initialized:
            return

        await asyncio.to_thread(self._initialize_sync)
        self._initialized = True
        logger.info(f"ChromaDBStore initialized with collection: {self.config.collection_name}")

    def _initialize_sync(self):
        """Synchronous initialization."""
        import chromadb
        from chromadb.config import Settings

        # Create persist directory if it doesn't exist
        os.makedirs(self.config.persist_directory, exist_ok=True)

        # Initialize ChromaDB client
        self._client = chromadb.PersistentClient(
            path=self.config.persist_directory,
            settings=Settings(anonymized_telemetry=False)
        )

        # Create embedding provider if not provided
        if self._embedding_provider is None:
            self._embedding_provider = create_embedding_provider(
                provider_type=self.config.embedding_provider,
                model_name=self.config.local_embedding_model,
            )

        # Get or create collection
        try:
            self._collection = self._client.get_collection(name=self.config.collection_name)
            logger.info(f"Loaded existing collection: {self.config.collection_name}")
        except Exception:
            # Collection doesn't exist, create it
            self._collection = self._client.create_collection(
                name=self.config.collection_name,
                metadata={"description": "SwarmSearch research records"},
            )
            logger.info(f"Created new collection: {self.config.collection_name}")

    def _ensure_initialized(self):
        """Ensure the store is initialized."""
        if not self._initialized:
            raise RuntimeError("ChromaDBStore not initialized. Call initialize() first.")

    async def close(self) -> None:
        """Close the ChromaDB connection."""
        # ChromaDB PersistentClient doesn't require explicit closing
        self._client = None
        self._collection = None
        self._initialized = False
        logger.info("ChromaDBStore closed")

    async def health_check(self) -> bool:
        """Check if ChromaDB is healthy."""
        try:
            if not self._initialized:
                await self.initialize()
            count = await self.count()
            return count >= 0
        except Exception as e:
            logger.error(f"ChromaDB health check failed: {e}")
            return False

    async def add(self, record: ResearchRecord) -> str:
        """Add a research record to the store."""
        self._ensure_initialized()
        return await asyncio.to_thread(self._add_sync, record)

    def _add_sync(self, record: ResearchRecord) -> str:
        """Synchronous add."""
        # Generate embedding
        embedding = self._embedding_provider._embed_text_sync(record.report_summary)

        # Add to collection
        self._collection.add(
            ids=[record.record_id],
            embeddings=[embedding],
            documents=[record.report_summary],
            metadatas=[record.to_metadata()],
        )
        logger.debug(f"Added record: {record.record_id}")
        return record.record_id

    async def add_batch(self, records: List[ResearchRecord]) -> List[str]:
        """Add multiple research records."""
        self._ensure_initialized()
        return await asyncio.to_thread(self._add_batch_sync, records)

    def _add_batch_sync(self, records: List[ResearchRecord]) -> List[str]:
        """Synchronous batch add."""
        if not records:
            return []

        ids = [r.record_id for r in records]
        documents = [r.report_summary for r in records]
        metadatas = [r.to_metadata() for r in records]

        # Generate embeddings
        embeddings = self._embedding_provider._embed_texts_sync(documents)

        # Add to collection
        self._collection.add(
            ids=ids,
            embeddings=embeddings,
            documents=documents,
            metadatas=metadatas,
        )
        logger.debug(f"Added {len(records)} records")
        return ids

    async def search(
        self,
        query: str,
        top_k: int = 5,
        filter_metadata: Optional[Dict[str, Any]] = None,
        similarity_threshold: Optional[float] = None,
    ) -> List[VectorSearchResult]:
        """Search for similar research records."""
        self._ensure_initialized()
        return await asyncio.to_thread(
            self._search_sync, query, top_k, filter_metadata, similarity_threshold
        )

    def _search_sync(
        self,
        query: str,
        top_k: int,
        filter_metadata: Optional[Dict[str, Any]],
        similarity_threshold: Optional[float],
    ) -> List[VectorSearchResult]:
        """Synchronous search."""
        # Generate query embedding
        query_embedding = self._embedding_provider._embed_text_sync(query)

        # Search collection
        results = self._collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k,
            where=filter_metadata,
            include=["metadatas", "documents", "distances"],
        )

        # Process results
        search_results = []
        threshold = similarity_threshold or self.config.similarity_threshold

        for i in range(len(results["ids"][0])):
            record_id = results["ids"][0][i]
            metadata = results["metadatas"][0][i]
            distance = results["distances"][0][i]
            document = results["documents"][0][i] if results["documents"][0] else None

            # Convert distance to similarity score (Chroma uses cosine distance, 0 = identical)
            similarity_score = 1.0 - distance

            # Apply threshold
            if similarity_score < threshold:
                continue

            # Create record
            record = ResearchRecord.from_metadata(metadata, document)
            record.record_id = record_id

            search_results.append(VectorSearchResult(
                record=record,
                similarity_score=similarity_score,
                distance=distance,
            ))

        return search_results

    async def get(self, record_id: str) -> Optional[ResearchRecord]:
        """Get a record by ID."""
        self._ensure_initialized()
        return await asyncio.to_thread(self._get_sync, record_id)

    def _get_sync(self, record_id: str) -> Optional[ResearchRecord]:
        """Synchronous get."""
        try:
            results = self._collection.get(
                ids=[record_id],
                include=["metadatas", "documents"],
            )
            if results["ids"]:
                metadata = results["metadatas"][0]
                document = results["documents"][0] if results["documents"] else None
                record = ResearchRecord.from_metadata(metadata, document)
                record.record_id = results["ids"][0]
                return record
            return None
        except Exception as e:
            logger.debug(f"Record not found: {record_id}, error: {e}")
            return None

    async def delete(self, record_id: str) -> bool:
        """Delete a record by ID."""
        self._ensure_initialized()
        return await asyncio.to_thread(self._delete_sync, record_id)

    def _delete_sync(self, record_id: str) -> bool:
        """Synchronous delete."""
        try:
            self._collection.delete(ids=[record_id])
            logger.debug(f"Deleted record: {record_id}")
            return True
        except Exception as e:
            logger.debug(f"Delete failed for {record_id}: {e}")
            return False

    async def list(
        self,
        limit: int = 100,
        offset: int = 0,
    ) -> List[ResearchRecord]:
        """List records (newest first)."""
        self._ensure_initialized()
        return await asyncio.to_thread(self._list_sync, limit, offset)

    def _list_sync(self, limit: int, offset: int) -> List[ResearchRecord]:
        """Synchronous list."""
        # Get all records (Chroma doesn't support sorting in get(), so we get all and sort)
        results = self._collection.get(
            include=["metadatas", "documents"],
        )

        records = []
        for i in range(len(results["ids"])):
            metadata = results["metadatas"][i]
            document = results["documents"][i] if results["documents"] else None
            record = ResearchRecord.from_metadata(metadata, document)
            record.record_id = results["ids"][i]
            records.append(record)

        # Sort by created_at descending
        records.sort(key=lambda r: r.created_at, reverse=True)

        # Apply pagination
        return records[offset:offset + limit]

    async def count(self) -> int:
        """Get total record count."""
        self._ensure_initialized()
        return await asyncio.to_thread(self._count_sync)

    def _count_sync(self) -> int:
        """Synchronous count."""
        return self._collection.count()

    async def clear(self) -> None:
        """Clear all records."""
        self._ensure_initialized()
        await asyncio.to_thread(self._clear_sync)

    def _clear_sync(self) -> None:
        """Synchronous clear."""
        # Delete and recreate collection
        self._client.delete_collection(name=self.config.collection_name)
        self._collection = self._client.create_collection(
            name=self.config.collection_name,
            metadata={"description": "SwarmSearch research records"},
        )
        logger.info(f"Cleared all records from {self.config.collection_name}")

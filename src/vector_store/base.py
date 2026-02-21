"""Abstract base class for vector stores."""

from abc import ABC, abstractmethod
from typing import List, Optional, Dict, Any

from .models import ResearchRecord, VectorSearchResult


class VectorStore(ABC):
    """Abstract base class for vector store implementations."""

    @abstractmethod
    async def initialize(self) -> None:
        """Initialize the vector store connection."""
        pass

    @abstractmethod
    async def close(self) -> None:
        """Close the vector store connection."""
        pass

    @abstractmethod
    async def health_check(self) -> bool:
        """Check if the vector store is healthy."""
        pass

    @abstractmethod
    async def add(self, record: ResearchRecord) -> str:
        """
        Add a research record to the vector store.

        Args:
            record: The research record to add

        Returns:
            The record ID
        """
        pass

    @abstractmethod
    async def add_batch(self, records: List[ResearchRecord]) -> List[str]:
        """
        Add multiple research records to the vector store.

        Args:
            records: List of research records to add

        Returns:
            List of record IDs
        """
        pass

    @abstractmethod
    async def search(
        self,
        query: str,
        top_k: int = 5,
        filter_metadata: Optional[Dict[str, Any]] = None,
        similarity_threshold: Optional[float] = None,
    ) -> List[VectorSearchResult]:
        """
        Search for similar research records.

        Args:
            query: Search query text
            top_k: Number of results to return
            filter_metadata: Optional metadata filters
            similarity_threshold: Minimum similarity score (0-1)

        Returns:
            List of search results with similarity scores
        """
        pass

    @abstractmethod
    async def get(self, record_id: str) -> Optional[ResearchRecord]:
        """
        Get a research record by ID.

        Args:
            record_id: The record ID

        Returns:
            The research record, or None if not found
        """
        pass

    @abstractmethod
    async def delete(self, record_id: str) -> bool:
        """
        Delete a research record by ID.

        Args:
            record_id: The record ID

        Returns:
            True if deleted, False if not found
        """
        pass

    @abstractmethod
    async def list(
        self,
        limit: int = 100,
        offset: int = 0,
    ) -> List[ResearchRecord]:
        """
        List research records, ordered by creation date (newest first).

        Args:
            limit: Maximum number of records to return
            offset: Offset for pagination

        Returns:
            List of research records
        """
        pass

    @abstractmethod
    async def count(self) -> int:
        """Get the total number of records in the store."""
        pass

    @abstractmethod
    async def clear(self) -> None:
        """Clear all records from the store."""
        pass

"""State models for the SwarmSearch research graph."""

from typing import Annotated, List, Optional, Dict, Any
from dataclasses import dataclass, field
from datetime import datetime
import operator


@dataclass
class SearchResult:
    """Represents a single search result."""
    title: str
    url: str
    snippet: str
    content: Optional[str] = None
    source_type: str = "web"
    relevance_score: float = 0.0
    timestamp: datetime = field(default_factory=datetime.now)


@dataclass
class SubQuery:
    """Represents a decomposed sub-query."""
    query: str
    purpose: str
    priority: int = 1
    depth: int = 0
    results: List[SearchResult] = field(default_factory=list)
    completed: bool = False
    confidence: float = 0.0


@dataclass
class ResearchNote:
    """Represents a research note or finding."""
    topic: str
    content: str
    sources: List[str] = field(default_factory=list)
    timestamp: datetime = field(default_factory=datetime.now)
    confidence: float = 0.0


@dataclass
class ResearchState:
    """Main state for the research graph."""
    # Original query
    original_query: str = ""

    # Decomposed sub-queries
    sub_queries: Annotated[List[SubQuery], operator.add] = field(default_factory=list)

    # Current active queries being processed
    active_queries: List[SubQuery] = field(default_factory=list)

    # Research notes and findings
    notes: Annotated[List[ResearchNote], operator.add] = field(default_factory=list)

    # Iteration tracking
    iteration: int = 0
    max_iterations: int = 5

    # Completion tracking
    completed: bool = False
    final_answer: Optional[str] = None
    confidence_score: float = 0.0

    # Metadata
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert state to dictionary."""
        return {
            "original_query": self.original_query,
            "sub_queries": len(self.sub_queries),
            "notes": len(self.notes),
            "iteration": self.iteration,
            "completed": self.completed,
            "confidence_score": self.confidence_score,
        }


@dataclass
class ResearchConfig:
    """Configuration for research workflow."""
    max_iterations: int = 5
    max_subqueries: int = 3
    min_confidence_score: float = 0.7
    enable_recursion: bool = True
    max_depth: int = 2
    search_timeout: int = 30
    llm_model: str = "gpt-4o-mini"
    temperature: float = 0.7

    @classmethod
    def from_env(cls) -> "ResearchConfig":
        """Create configuration from environment variables."""
        import os

        return cls(
            max_iterations=int(os.getenv("RESEARCH_MAX_ITERATIONS", "5")),
            max_subqueries=int(os.getenv("RESEARCH_MAX_SUBQUERIES", "3")),
            min_confidence_score=float(os.getenv("RESEARCH_MIN_CONFIDENCE", "0.7")),
            enable_recursion=os.getenv("RESEARCH_ENABLE_RECURSION", "true").lower() == "true",
            max_depth=int(os.getenv("RESEARCH_MAX_DEPTH", "2")),
            search_timeout=int(os.getenv("RESEARCH_SEARCH_TIMEOUT", "30")),
            llm_model=os.getenv("LLM_MODEL", "gpt-4o-mini"),
            temperature=float(os.getenv("LLM_TEMPERATURE", "0.7")),
        )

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
    openai_api_key: Optional[str] = None
    openai_api_base: Optional[str] = None

    @classmethod
    def from_env(cls) -> "ResearchConfig":
        """Create configuration from environment variables and keys.json."""
        import os
        from ..utils.helpers import load_llm_config

        # Load from keys.json using LLM_PROVIDER and LLM_MODEL_KEY env vars
        provider = os.getenv("LLM_PROVIDER", "alibaba")
        model_key = os.getenv("LLM_MODEL_KEY", "qwen-flash")

        config_data = load_llm_config(provider, model_key)

        if not config_data:
            print(f"Warning: Could not load config for {provider}/{model_key}, using defaults")
            config_data = {}
        else:
            print(f"Loaded LLM config from keys.json: {provider}/{model_key}")

        return cls(
            max_iterations=int(os.getenv("RESEARCH_MAX_ITERATIONS", "5")),
            max_subqueries=int(os.getenv("RESEARCH_MAX_SUBQUERIES", "3")),
            min_confidence_score=float(os.getenv("RESEARCH_MIN_CONFIDENCE", "0.7")),
            enable_recursion=os.getenv("RESEARCH_ENABLE_RECURSION", "True").lower() == "true",
            max_depth=int(os.getenv("RESEARCH_MAX_DEPTH", "2")),
            search_timeout=int(os.getenv("RESEARCH_SEARCH_TIMEOUT", os.getenv("SEARCH_TIMEOUT", "30"))),
            llm_model=config_data.get("model_name") or os.getenv("LLM_MODEL", "gpt-4o-mini"),
            temperature=float(os.getenv("LLM_TEMPERATURE", "0.7")),
            openai_api_key=config_data.get("api_key") or os.getenv("OPENAI_API_KEY"),
            openai_api_base=config_data.get("base_url") or os.getenv("OPENAI_API_BASE"),
        )

"""SwarmSearch - Deep Research System using LangGraph."""

__version__ = "0.1.0"
__author__ = "SwarmSearch Team"

from .utils.env_loader import bootstrap_env

# Load .env and keys.json as early as possible for all import paths.
bootstrap_env()

from .models.state import ResearchState, ResearchConfig
from .tools.search import SearchManager
from .graph.builder import create_research_graph

__all__ = [
    "ResearchState",
    "ResearchConfig",
    "SearchManager",
    "create_research_graph",
]

"""SwarmSearch - Deep Research System using LangGraph."""

__version__ = "0.1.0"
__author__ = "SwarmSearch Team"

from .models.state import ResearchState, ResearchConfig
from .tools.search import SearchManager
from .graph.builder import create_research_graph

__all__ = [
    "ResearchState",
    "ResearchConfig",
    "SearchManager",
    "create_research_graph",
]

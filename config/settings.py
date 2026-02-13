"""Configuration settings for SwarmSearch."""

import os
from dataclasses import dataclass
from typing import Optional


@dataclass
class SearchConfig:
    """Search API configuration."""
    tavily_api_key: Optional[str] = None
    serper_api_key: Optional[str] = None
    max_search_results: int = 5
    search_timeout: int = 30

    def __post_init__(self):
        if self.tavily_api_key is None:
            self.tavily_api_key = os.getenv("TAVILY_API_KEY")
        if self.serper_api_key is None:
            self.serper_api_key = os.getenv("SERPER_API_KEY")


@dataclass
class LLMConfig:
    """LLM configuration."""
    model_name: str = "gpt-4o-mini"
    temperature: float = 0.7
    max_tokens: int = 4096
    api_key: Optional[str] = None

    def __post_init__(self):
        if self.api_key is None:
            self.api_key = os.getenv("OPENAI_API_KEY")


@dataclass
class ResearchConfig:
    """Research workflow configuration."""
    max_iterations: int = 5
    max_subqueries: int = 3
    min_confidence_score: float = 0.7
    enable_recursion: bool = True
    max_depth: int = 2


@dataclass
class AppConfig:
    """Application configuration."""
    search: SearchConfig
    llm: LLMConfig
    research: ResearchConfig

    @classmethod
    def from_env(cls) -> "AppConfig":
        """Create configuration from environment variables."""
        return cls(
            search=SearchConfig(),
            llm=LLMConfig(),
            research=ResearchConfig()
        )

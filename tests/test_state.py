"""Tests for state models."""

import pytest
from datetime import datetime

from src.models.state import (
    SearchResult,
    SubQuery,
    ResearchNote,
    ResearchState,
    ResearchConfig,
)


class TestSearchResult:
    """Test SearchResult model."""

    def test_create_search_result(self):
        """Test creating a SearchResult."""
        result = SearchResult(
            title="Test Title",
            url="https://example.com",
            snippet="Test snippet",
            content="Full content",
            relevance_score=0.85
        )

        assert result.title == "Test Title"
        assert result.url == "https://example.com"
        assert result.snippet == "Test snippet"
        assert result.content == "Full content"
        assert result.relevance_score == 0.85
        assert result.source_type == "web"
        assert isinstance(result.timestamp, datetime)


class TestSubQuery:
    """Test SubQuery model."""

    def test_create_subquery(self):
        """Test creating a SubQuery."""
        sq = SubQuery(
            query="test query",
            purpose="testing",
            priority=1,
            depth=0
        )

        assert sq.query == "test query"
        assert sq.purpose == "testing"
        assert sq.priority == 1
        assert sq.depth == 0
        assert sq.results == []
        assert sq.completed is False
        assert sq.confidence == 0.0

    def test_subquery_with_results(self):
        """Test SubQuery with search results."""
        result = SearchResult(
            title="Test",
            url="https://example.com",
            snippet="Test snippet",
            relevance_score=0.9
        )

        sq = SubQuery(
            query="test",
            purpose="testing",
            results=[result],
            completed=True,
            confidence=0.9
        )

        assert len(sq.results) == 1
        assert sq.completed is True
        assert sq.confidence == 0.9


class TestResearchNote:
    """Test ResearchNote model."""

    def test_create_note(self):
        """Test creating a ResearchNote."""
        note = ResearchNote(
            topic="Test Topic",
            content="Test content",
            sources=["https://example.com"],
            confidence=0.85
        )

        assert note.topic == "Test Topic"
        assert note.content == "Test content"
        assert note.sources == ["https://example.com"]
        assert note.confidence == 0.85
        assert isinstance(note.timestamp, datetime)


class TestResearchState:
    """Test ResearchState model."""

    def test_create_state(self):
        """Test creating a ResearchState."""
        state = ResearchState(
            original_query="test query",
            max_iterations=5
        )

        assert state.original_query == "test query"
        assert state.max_iterations == 5
        assert state.iteration == 0
        assert state.confidence_score == 0.0
        assert state.completed is False
        assert state.final_answer is None
        assert state.sub_queries == []
        assert state.active_queries == []
        assert state.notes == []

    def test_state_to_dict(self):
        """Test converting state to dictionary."""
        state = ResearchState(
            original_query="test",
            max_iterations=5
        )

        # Add some data
        from src.models.state import SubQuery, ResearchNote
        state.sub_queries = [SubQuery(query="q1", purpose="test")]
        state.notes = [ResearchNote(topic="t1", content="test")]
        state.iteration = 2
        state.confidence_score = 0.75

        d = state.to_dict()

        assert d["original_query"] == "test"
        assert d["sub_queries"] == 1
        assert d["notes"] == 1
        assert d["iteration"] == 2
        assert d["confidence_score"] == 0.75


class TestResearchConfig:
    """Test ResearchConfig model."""

    def test_default_config(self):
        """Test default configuration."""
        config = ResearchConfig()

        assert config.max_iterations == 5
        assert config.max_subqueries == 3
        assert config.min_confidence_score == 0.7
        assert config.enable_recursion is True
        assert config.max_depth == 2
        assert config.search_timeout == 30
        assert config.llm_model == "gpt-4o-mini"
        assert config.temperature == 0.7

    def test_custom_config(self):
        """Test custom configuration."""
        config = ResearchConfig(
            max_iterations=10,
            llm_model="gpt-4o",
            temperature=0.5
        )

        assert config.max_iterations == 10
        assert config.llm_model == "gpt-4o"
        assert config.temperature == 0.5
        # Other values should be defaults
        assert config.max_subqueries == 3

    def test_from_env(self, monkeypatch):
        """Test loading configuration from environment variables."""
        # Set environment variables
        monkeypatch.setenv("RESEARCH_MAX_ITERATIONS", "7")
        monkeypatch.setenv("RESEARCH_MAX_SUBQUERIES", "5")
        monkeypatch.setenv("RESEARCH_MIN_CONFIDENCE", "0.85")
        monkeypatch.setenv("RESEARCH_ENABLE_RECURSION", "false")
        monkeypatch.setenv("RESEARCH_MAX_DEPTH", "3")
        monkeypatch.setenv("RESEARCH_SEARCH_TIMEOUT", "45")
        monkeypatch.setenv("LLM_MODEL", "gpt-4o")
        monkeypatch.setenv("LLM_TEMPERATURE", "0.3")

        config = ResearchConfig.from_env()

        assert config.max_iterations == 7
        assert config.max_subqueries == 5
        assert config.min_confidence_score == 0.85
        assert config.enable_recursion is False
        assert config.max_depth == 3
        assert config.search_timeout == 45
        assert config.llm_model == "gpt-4o"
        assert config.temperature == 0.3

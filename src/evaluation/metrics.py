"""Evaluation metrics for SwarmSearch research quality assessment."""

from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field
from enum import Enum


class CitationFormat(Enum):
    """Supported academic citation formats."""
    APA = "apa"
    MLA = "mla"
    CHICAGO = "chicago"
    GB7714 = "gb7714"  # 中国国家标准


@dataclass
class ReportQualityMetrics:
    """Metrics for assessing research report quality."""

    # Academic rigor (25%)
    academic_rigor_score: float = 0.0
    has_methodology_section: bool = False
    has_proper_citations: bool = False
    citation_format: Optional[CitationFormat] = None
    citation_count: int = 0
    technical_depth_score: float = 0.0

    # Structural completeness (15%)
    structure_score: float = 0.0
    has_executive_summary: bool = False
    has_introduction: bool = False
    has_analysis_section: bool = False
    has_conclusion: bool = False
    has_references: bool = False
    section_count: int = 0

    # Factual accuracy (20%)
    factual_accuracy_score: float = 0.0
    verified_claims_ratio: float = 0.0
    cross_referenced_count: int = 0
    contradictory_claims_count: int = 0

    # Overall
    word_count: int = 0
    readability_score: float = 0.0

    def get_section_completeness_ratio(self) -> float:
        """Calculate ratio of present sections."""
        expected = ["has_executive_summary", "has_introduction", "has_analysis_section",
                   "has_conclusion", "has_references"]
        present = sum(1 for attr in expected if getattr(self, attr, False))
        return present / len(expected) if expected else 0.0

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "academic_rigor_score": self.academic_rigor_score,
            "has_methodology_section": self.has_methodology_section,
            "has_proper_citations": self.has_proper_citations,
            "citation_format": self.citation_format.value if self.citation_format else None,
            "citation_count": self.citation_count,
            "technical_depth_score": self.technical_depth_score,
            "structure_score": self.structure_score,
            "has_executive_summary": self.has_executive_summary,
            "has_introduction": self.has_introduction,
            "has_analysis_section": self.has_analysis_section,
            "has_conclusion": self.has_conclusion,
            "has_references": self.has_references,
            "section_count": self.section_count,
            "factual_accuracy_score": self.factual_accuracy_score,
            "verified_claims_ratio": self.verified_claims_ratio,
            "cross_referenced_count": self.cross_referenced_count,
            "contradictory_claims_count": self.contradictory_claims_count,
            "word_count": self.word_count,
            "readability_score": self.readability_score,
        }


@dataclass
class AgentCollaborationMetrics:
    """Metrics for assessing agent collaboration quality."""

    # Task allocation (10%)
    task_allocation_score: float = 0.0
    agents_used: List[str] = field(default_factory=list)
    redundant_tasks_count: int = 0
    task_distribution_balance: float = 0.0

    # Information flow (10%)
    information_flow_score: float = 0.0
    handoff_count: int = 0
    shared_memory_writes: int = 0
    shared_memory_reads: int = 0
    information_loss_count: int = 0

    # Error recovery (5%)
    error_recovery_score: float = 0.0
    error_count: int = 0
    successful_recoveries: int = 0
    fallback_usage_count: int = 0

    total_execution_time_seconds: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "task_allocation_score": self.task_allocation_score,
            "agents_used": self.agents_used,
            "redundant_tasks_count": self.redundant_tasks_count,
            "task_distribution_balance": self.task_distribution_balance,
            "information_flow_score": self.information_flow_score,
            "handoff_count": self.handoff_count,
            "shared_memory_writes": self.shared_memory_writes,
            "shared_memory_reads": self.shared_memory_reads,
            "information_loss_count": self.information_loss_count,
            "error_recovery_score": self.error_recovery_score,
            "error_count": self.error_count,
            "successful_recoveries": self.successful_recoveries,
            "fallback_usage_count": self.fallback_usage_count,
            "total_execution_time_seconds": self.total_execution_time_seconds,
        }


@dataclass
class SearchQualityMetrics:
    """Metrics for assessing search quality."""

    # Source diversity (10%)
    source_diversity_score: float = 0.0
    unique_domains: List[str] = field(default_factory=list)
    domain_count: int = 0
    academic_domain_count: int = 0
    government_domain_count: int = 0
    news_domain_count: int = 0

    # Timeliness (5%)
    timeliness_score: float = 0.0
    recent_sources_count: int = 0  # Last 2 years
    outdated_sources_count: int = 0  # Older than 5 years

    total_results_count: int = 0
    credible_sources_ratio: float = 0.0
    high_credibility_sources_count: int = 0

    def get_academic_ratio(self) -> float:
        """Calculate ratio of academic sources."""
        return self.academic_domain_count / self.domain_count if self.domain_count > 0 else 0.0

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "source_diversity_score": self.source_diversity_score,
            "unique_domains": self.unique_domains,
            "domain_count": self.domain_count,
            "academic_domain_count": self.academic_domain_count,
            "government_domain_count": self.government_domain_count,
            "news_domain_count": self.news_domain_count,
            "timeliness_score": self.timeliness_score,
            "recent_sources_count": self.recent_sources_count,
            "outdated_sources_count": self.outdated_sources_count,
            "total_results_count": self.total_results_count,
            "credible_sources_ratio": self.credible_sources_ratio,
            "high_credibility_sources_count": self.high_credibility_sources_count,
            "academic_ratio": self.get_academic_ratio(),
        }


def calculate_composite_score(
    report_metrics: ReportQualityMetrics,
    agent_metrics: AgentCollaborationMetrics,
    search_metrics: SearchQualityMetrics,
    weights: Optional[Dict[str, float]] = None
) -> float:
    """
    Calculate composite quality score with weighted components.

    Default weights from the plan:
    - Report quality: 60% (25% academic + 15% structure + 20% factual)
    - Agent collaboration: 25% (10% allocation + 10% flow + 5% recovery)
    - Search quality: 15% (10% diversity + 5% timeliness)
    """
    if weights is None:
        weights = {
            "academic_rigor": 0.25,
            "structure": 0.15,
            "factual_accuracy": 0.20,
            "task_allocation": 0.10,
            "information_flow": 0.10,
            "error_recovery": 0.05,
            "source_diversity": 0.10,
            "timeliness": 0.05,
        }

    # Calculate component scores
    academic_component = report_metrics.academic_rigor_score * weights["academic_rigor"]
    structure_component = report_metrics.structure_score * weights["structure"]
    factual_component = report_metrics.factual_accuracy_score * weights["factual_accuracy"]

    allocation_component = agent_metrics.task_allocation_score * weights["task_allocation"]
    flow_component = agent_metrics.information_flow_score * weights["information_flow"]
    recovery_component = agent_metrics.error_recovery_score * weights["error_recovery"]

    diversity_component = search_metrics.source_diversity_score * weights["source_diversity"]
    timeliness_component = search_metrics.timeliness_score * weights["timeliness"]

    total = (
        academic_component + structure_component + factual_component +
        allocation_component + flow_component + recovery_component +
        diversity_component + timeliness_component
    )

    return min(max(total, 0.0), 1.0)

"""SwarmSearch Evaluation Module - Tools for assessing research quality and agent performance."""

from .metrics import (
    ReportQualityMetrics,
    AgentCollaborationMetrics,
    SearchQualityMetrics,
    calculate_composite_score,
)
from .report_parser import ReportParser, ResearchReport
from .evaluator import ResearchEvaluator, EvaluationResult

__all__ = [
    "ReportQualityMetrics",
    "AgentCollaborationMetrics",
    "SearchQualityMetrics",
    "calculate_composite_score",
    "ReportParser",
    "ResearchReport",
    "ResearchEvaluator",
    "EvaluationResult",
]

"""Research Evaluator - Main evaluation engine for SwarmSearch."""

import asyncio
import json
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List, Optional, Callable
from dataclasses import dataclass, field
from urllib.parse import urlparse

from .metrics import (
    ReportQualityMetrics,
    AgentCollaborationMetrics,
    SearchQualityMetrics,
    calculate_composite_score,
)
from .report_parser import ReportParser, ResearchReport


@dataclass
class EvaluationResult:
    """Result of a comprehensive evaluation."""

    query: str
    timestamp: datetime = field(default_factory=datetime.now)
    report_metrics: Optional[ReportQualityMetrics] = None
    agent_metrics: Optional[AgentCollaborationMetrics] = None
    search_metrics: Optional[SearchQualityMetrics] = None
    composite_score: float = 0.0
    raw_report_path: Optional[str] = None
    notes: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "query": self.query,
            "timestamp": self.timestamp.isoformat(),
            "report_metrics": self.report_metrics.to_dict() if self.report_metrics else None,
            "agent_metrics": self.agent_metrics.to_dict() if self.agent_metrics else None,
            "search_metrics": self.search_metrics.to_dict() if self.search_metrics else None,
            "composite_score": self.composite_score,
            "raw_report_path": self.raw_report_path,
            "notes": self.notes,
        }

    def save(self, output_path: str):
        """Save evaluation result to file."""
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(self.to_dict(), f, ensure_ascii=False, indent=2)

    @classmethod
    def load(cls, input_path: str) -> 'EvaluationResult':
        """Load evaluation result from file."""
        with open(input_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        result = cls(
            query=data.get("query", ""),
            timestamp=datetime.fromisoformat(data.get("timestamp", datetime.now().isoformat())),
            raw_report_path=data.get("raw_report_path"),
            notes=data.get("notes", []),
            composite_score=data.get("composite_score", 0.0),
        )
        return result


class ResearchEvaluator:
    """Main evaluation engine for SwarmSearch research quality."""

    ACADEMIC_QUERIES = [
        "Transformers架构在自然语言处理中的演进路径与技术局限性分析",
        "注意力机制的数学原理与优化策略研究",
        "大语言模型的对齐问题与安全边界探索",
    ]

    def __init__(self, output_dir: str = "reports/evaluation"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.report_parser = ReportParser()

    def evaluate_report(
        self,
        markdown_content: str,
        query: str,
        execution_logs: Optional[Dict[str, Any]] = None,
    ) -> EvaluationResult:
        """
        Evaluate a research report comprehensively.

        Args:
            markdown_content: The markdown report content
            query: The original research query
            execution_logs: Optional execution logs for agent/search metrics

        Returns:
            EvaluationResult with all metrics
        """
        result = EvaluationResult(query=query)

        # Parse report
        report = self.report_parser.parse(markdown_content)

        # Extract report quality metrics
        result.report_metrics = self.report_parser.extract_quality_metrics(report)

        # Extract agent collaboration metrics (from logs if available)
        if execution_logs:
            result.agent_metrics = self._extract_agent_metrics(execution_logs)
        else:
            result.agent_metrics = AgentCollaborationMetrics()

        # Extract search quality metrics
        if execution_logs:
            result.search_metrics = self._extract_search_metrics(execution_logs, report.sources)
        else:
            result.search_metrics = self._infer_search_metrics(report)

        # Calculate composite score
        result.composite_score = calculate_composite_score(
            result.report_metrics,
            result.agent_metrics,
            result.search_metrics
        )

        return result

    def evaluate_from_file(
        self,
        report_path: str,
        query: Optional[str] = None,
        execution_logs_path: Optional[str] = None,
    ) -> EvaluationResult:
        """Evaluate a report from a file."""
        with open(report_path, 'r', encoding='utf-8') as f:
            content = f.read()

        execution_logs = None
        if execution_logs_path and Path(execution_logs_path).exists():
            with open(execution_logs_path, 'r', encoding='utf-8') as f:
                execution_logs = json.load(f)

        if query is None:
            # Try to infer from filename or report content
            filename = Path(report_path).stem
            if '_' in filename:
                parts = filename.split('_')
                # Try to extract query from filename
                query_candidate = ' '.join(parts[:-2]) if len(parts) > 2 else filename
                query = query_candidate.replace('_', ' ')

        result = self.evaluate_report(content, query or "Unknown query", execution_logs)
        result.raw_report_path = report_path
        return result

    def compare_evaluations(
        self,
        baseline: EvaluationResult,
        improved: EvaluationResult,
    ) -> Dict[str, Any]:
        """Compare two evaluation results to measure improvement."""
        comparison = {
            "query": baseline.query,
            "baseline_score": baseline.composite_score,
            "improved_score": improved.composite_score,
            "absolute_improvement": improved.composite_score - baseline.composite_score,
            "percent_improvement": 0.0,
            "metrics_improved": [],
            "metrics_declined": [],
        }

        if baseline.composite_score > 0:
            comparison["percent_improvement"] = (
                (improved.composite_score - baseline.composite_score) / baseline.composite_score * 100
            )

        # Compare report quality metrics
        if baseline.report_metrics and improved.report_metrics:
            if improved.report_metrics.academic_rigor_score > baseline.report_metrics.academic_rigor_score:
                comparison["metrics_improved"].append("academic_rigor")
            elif improved.report_metrics.academic_rigor_score < baseline.report_metrics.academic_rigor_score:
                comparison["metrics_declined"].append("academic_rigor")

            if improved.report_metrics.factual_accuracy_score > baseline.report_metrics.factual_accuracy_score:
                comparison["metrics_improved"].append("factual_accuracy")
            elif improved.report_metrics.factual_accuracy_score < baseline.report_metrics.factual_accuracy_score:
                comparison["metrics_declined"].append("factual_accuracy")

        # Compare search metrics
        if baseline.search_metrics and improved.search_metrics:
            baseline_academic_ratio = baseline.search_metrics.get_academic_ratio()
            improved_academic_ratio = improved.search_metrics.get_academic_ratio()
            if improved_academic_ratio > baseline_academic_ratio:
                comparison["metrics_improved"].append("academic_source_ratio")
            elif improved_academic_ratio < baseline_academic_ratio:
                comparison["metrics_declined"].append("academic_source_ratio")

        return comparison

    def generate_summary_report(
        self,
        evaluations: List[EvaluationResult],
        output_path: Optional[str] = None,
    ) -> str:
        """Generate a summary report of multiple evaluations."""
        if not evaluations:
            return "No evaluations to summarize."

        avg_score = sum(e.composite_score for e in evaluations) / len(evaluations)
        max_score = max(e.composite_score for e in evaluations)
        min_score = min(e.composite_score for e in evaluations)

        lines = [
            "# SwarmSearch Evaluation Summary\n",
            f"**Date:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            f"**Total Evaluations:** {len(evaluations)}",
            "",
            "## Overall Statistics",
            "",
            f"- Average Score: {avg_score:.2%}",
            f"- Max Score: {max_score:.2%}",
            f"- Min Score: {min_score:.2%}",
            "",
            "## Individual Evaluations",
            "",
        ]

        for i, eval_result in enumerate(evaluations, 1):
            lines.append(f"### {i}. {eval_result.query}")
            lines.append(f"- Score: {eval_result.composite_score:.2%}")
            if eval_result.report_metrics:
                lines.append(f"- Academic Rigor: {eval_result.report_metrics.academic_rigor_score:.2%}")
                lines.append(f"- Factual Accuracy: {eval_result.report_metrics.factual_accuracy_score:.2%}")
            if eval_result.search_metrics:
                lines.append(f"- Academic Sources: {eval_result.search_metrics.get_academic_ratio():.2%}")
            lines.append("")

        summary = "\n".join(lines)

        if output_path:
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(summary)

        return summary

    def _extract_agent_metrics(self, logs: Dict[str, Any]) -> AgentCollaborationMetrics:
        """Extract agent metrics from execution logs."""
        metrics = AgentCollaborationMetrics()

        # Extract from logs if available
        if "agents_used" in logs:
            metrics.agents_used = logs["agents_used"]
        if "handoff_count" in logs:
            metrics.handoff_count = logs["handoff_count"]
        if "execution_time" in logs:
            metrics.total_execution_time_seconds = logs["execution_time"]
        if "shared_memory_writes" in logs:
            metrics.shared_memory_writes = logs["shared_memory_writes"]
        if "shared_memory_reads" in logs:
            metrics.shared_memory_reads = logs["shared_memory_reads"]

        # Calculate scores based on available data
        if metrics.agents_used:
            # Task allocation score: more agents used (up to 7) is better
            metrics.task_allocation_score = min(len(metrics.agents_used) / 7.0, 1.0)

        if metrics.handoff_count > 0:
            # Information flow score: handoffs indicate collaboration
            metrics.information_flow_score = min(metrics.handoff_count / 6.0, 1.0)

        metrics.error_recovery_score = 1.0  # Default if no errors

        return metrics

    def _extract_search_metrics(
        self,
        logs: Dict[str, Any],
        sources: List[str],
    ) -> SearchQualityMetrics:
        """Extract search metrics from execution logs and sources."""
        metrics = SearchQualityMetrics()

        # Process sources
        metrics.unique_domains = []
        seen_domains = set()
        for url in sources:
            try:
                domain = urlparse(url).netloc.lower()
                if domain.startswith('www.'):
                    domain = domain[4:]
                if domain and domain not in seen_domains:
                    seen_domains.add(domain)
                    metrics.unique_domains.append(domain)
            except Exception:
                continue

        metrics.domain_count = len(metrics.unique_domains)
        metrics.total_results_count = len(sources)

        # Count academic domains
        academic_indicators = [
            'edu', 'ac.', 'arxiv.org', 'nature.com', 'science.org',
            'ieee.org', 'acm.org', 'sciencedirect', 'springer', 'wiley',
            'pubmed', 'ncbi.', 'scholar.google'
        ]

        for domain in metrics.unique_domains:
            is_academic = any(ind in domain for ind in academic_indicators)
            is_gov = 'gov.' in domain or domain.endswith('.gov')
            is_news = any(nd in domain for nd in ['reuters', 'ap.org', 'bloomberg', 'bbc', 'cnn'])

            if is_academic:
                metrics.academic_domain_count += 1
            if is_gov:
                metrics.government_domain_count += 1
            if is_news:
                metrics.news_domain_count += 1

        # Calculate diversity score
        if metrics.domain_count > 0:
            metrics.source_diversity_score = min(metrics.domain_count / 5.0, 1.0)

        # Calculate credible ratio
        credible = metrics.academic_domain_count + metrics.government_domain_count + metrics.news_domain_count
        if metrics.domain_count > 0:
            metrics.credible_sources_ratio = credible / metrics.domain_count

        metrics.high_credibility_sources_count = metrics.academic_domain_count + metrics.government_domain_count
        metrics.timeliness_score = 0.7  # Default if no date info

        return metrics

    def _infer_search_metrics(self, report: ResearchReport) -> SearchQualityMetrics:
        """Infer search metrics just from the report."""
        return self._extract_search_metrics({}, report.sources)

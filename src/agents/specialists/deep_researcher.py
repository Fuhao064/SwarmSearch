"""Deep Researcher Agent - Performs recursive deep research on complex topics."""

from typing import Dict, Any, List, Optional
from datetime import datetime

from ..base import BaseAgent, AgentContext, AgentResult, AgentCapability, HandoffRequest, HandoffReason
from ..context import ResearchFinding


class DeepResearcherAgent(BaseAgent):
    """
    Deep Researcher Agent - Performs recursive deep research on specific sub-topics.

    Capabilities:
    - Identify sub-topics requiring deep exploration
    - Execute recursive search on identified areas
    - Build detailed knowledge graphs
    - Generate deep dive analysis reports
    """

    def __init__(
        self,
        llm_config: Optional[Dict[str, Any]] = None,
        max_depth: int = 2
    ):
        instructions = """You are a Deep Research Expert. Your task is to conduct in-depth exploration of specific sub-topics.

When given knowledge gaps or areas requiring deeper investigation, you must:
1. Identify specific sub-topics that need deeper exploration
2. Formulate targeted research questions for each sub-topic
3. Execute focused searches to gather detailed information
4. Build a detailed understanding of each sub-topic
5. Identify relationships and connections between sub-topics
6. Synthesize deep dive findings into comprehensive insights

You work recursively - if a sub-topic reveals deeper questions, pursue them.
Maintain depth limits to avoid infinite recursion.

Output your deep research as:
- Sub-topics Explored: Each with detailed findings
- Key Insights: Deep discoveries from investigation
- Relationships: Connections between sub-topics
- Remaining Questions: What still needs investigation
- Confidence: How thorough the deep research was

Be thorough and don't stop at surface-level findings."""

        super().__init__(
            name="DeepResearcherAgent",
            instructions=instructions,
            tools=[],
            llm_config=llm_config,
            handoff_options=[
                "SearchExecutorAgent",
                "InformationSynthesizerAgent",
                "ReportWriterAgent"
            ]
        )

        self.max_depth = max_depth
        self.current_depth = 0

    def _register_capabilities(self):
        """Register agent capabilities."""
        self.capabilities.extend([
            AgentCapability(
                name="subtopic_identification",
                description="Identify sub-topics requiring deep exploration",
                input_types=["research_topic", "current_knowledge"],
                output_types=["sub_topics", "research_questions"],
                complexity="high"
            ),
            AgentCapability(
                name="recursive_research",
                description="Execute recursive deep research on identified sub-topics",
                input_types=["sub_topics", "depth_requirement"],
                output_types=["deep_findings", "detailed_insights"],
                complexity="high"
            ),
            AgentCapability(
                name="knowledge_graph_construction",
                description="Build detailed knowledge graphs from deep research",
                input_types=["research_findings"],
                output_types=["knowledge_graph", "relationship_map"],
                complexity="high"
            )
        ])

    async def execute(self, context: AgentContext) -> AgentResult:
        """Execute deep research."""
        start_time = datetime.now()

        try:
            # Get knowledge gaps from synthesis
            synthesis = await self.shared_memory.read(
                "synthesis_results",
                self.name,
                {}
            )

            gaps = synthesis.get("knowledge_gaps", [])

            if not gaps:
                # No gaps to research - return success
                duration = (datetime.now() - start_time).total_seconds()

                return AgentResult(
                    success=True,
                    output={"message": "No knowledge gaps requiring deep research"},
                    context_updates={"deep_research_skipped": True},
                    message="No knowledge gaps identified for deep research",
                    execution_time=duration,
                    confidence=1.0
                )

            # Perform deep research on identified gaps
            deep_findings = []
            for gap in gaps[:3]:  # Limit to top 3 gaps
                finding = await self._research_gap(gap, context)
                deep_findings.append(finding)

            # Store deep research results
            deep_research_results = {
                "gaps_researched": len(deep_findings),
                "findings": deep_findings,
                "completed_at": datetime.now().isoformat()
            }

            await self.shared_memory.write(
                "deep_research_results",
                deep_research_results,
                self.name
            )

            # Create findings
            for finding in deep_findings:
                research_finding = ResearchFinding(
                    topic=f"Deep Research: {finding.get('gap_topic', 'Unknown')}",
                    content=finding.get("summary", ""),
                    confidence=finding.get("confidence", 0.7),
                    sources=finding.get("sources", []),
                    contributed_by=self.name,
                    metadata={
                        "research_type": "deep_dive",
                        "gap_type": finding.get("gap_type", "unknown")
                    }
                )
                await context.add_finding(research_finding)

            duration = (datetime.now() - start_time).total_seconds()

            return AgentResult(
                success=True,
                output=deep_research_results,
                context_updates={
                    "deep_research_complete": True,
                    "gaps_researched": len(deep_findings)
                },
                message=f"Completed deep research on {len(deep_findings)} knowledge gaps",
                execution_time=duration,
                confidence=0.75
            )

        except Exception as e:
            duration = (datetime.now() - start_time).total_seconds()

            return AgentResult(
                success=False,
                output=None,
                context_updates={"error": str(e)},
                message=f"Deep research failed: {str(e)}",
                execution_time=duration,
                confidence=0.0
            )

    async def _research_gap(
        self,
        gap: Dict[str, Any],
        context: AgentContext
    ) -> Dict[str, Any]:
        """Research a specific knowledge gap."""
        gap_topic = gap.get("concept", "Unknown topic")
        gap_type = gap.get("type", "unknown")

        # In a full implementation, this would:
        # 1. Formulate specific research questions
        # 2. Execute targeted searches
        # 3. Analyze and synthesize findings
        # For now, create a structured placeholder

        return {
            "gap_topic": gap_topic,
            "gap_type": gap_type,
            "summary": f"Research on '{gap_topic}' identified through gap analysis. "
                      f"This area was flagged as having limited coverage ({gap.get('current_sources', 0)} sources). "
                      f"Further investigation would be needed for comprehensive understanding.",
            "sources": [],  # Would be populated with actual research
            "confidence": 0.6,  # Lower confidence due to limited research
            "recommendations": [
                f"Conduct additional searches specifically targeting '{gap_topic}'",
                "Look for academic or expert sources on this topic",
                "Consider related concepts and synonyms"
            ]
        }

    def _calculate_overall_confidence(
        self,
        total_sources: int,
        credible_sources: int,
        conflict_count: int,
        gap_count: int
    ) -> float:
        """Calculate overall confidence score."""
        if total_sources == 0:
            return 0.0

        # Base confidence from credible sources ratio
        base_confidence = credible_sources / total_sources

        # Penalize for conflicts
        conflict_penalty = min(conflict_count * 0.1, 0.3)

        # Penalize for gaps
        gap_penalty = min(gap_count * 0.05, 0.2)

        confidence = base_confidence - conflict_penalty - gap_penalty
        return max(0.0, min(1.0, confidence))

    def _extract_domain(self, url: str) -> str:
        """Extract domain from URL."""
        try:
            from urllib.parse import urlparse
            parsed = urlparse(url)
            domain = parsed.netloc.lower()

            if domain.startswith("www."):
                domain = domain[4:]

            return domain
        except Exception:
            return ""

    async def should_handoff(
        self,
        context: AgentContext,
        result: AgentResult
    ) -> Optional[HandoffRequest]:
        """Determine if validated results should be synthesized."""
        if not result.success:
            return None

        # Handoff to synthesizer
        return HandoffRequest(
            from_agent=self.name,
            to_agent="InformationSynthesizerAgent",
            reason=HandoffReason.VALIDATION_NEEDED,
            reason_description="Sources validated, synthesize findings",
            context_summary=f"Validated {result.output.get('total_sources', 0)} sources",
            deliverables=await self.prepare_deliverables(context),
            next_steps="Synthesize validated findings into coherent insights"
        )

"""Query Analyst Agent - Analyzes research queries and identifies key concepts."""

from typing import Dict, Any, List, Optional
from dataclasses import dataclass
import json

from ..base import BaseAgent, AgentResult, AgentCapability, HandoffRequest, HandoffReason
from ..context import AgentContext, ResearchFinding


@dataclass
class QueryAnalysis:
    """Result of query analysis."""
    original_query: str
    key_concepts: List[str]
    entities: List[Dict[str, str]]  # entity, type, relevance
    research_angles: List[str]
    suggested_sub_queries: List[Dict[str, str]]  # query, purpose, priority
    estimated_complexity: str  # low, medium, high
    recommended_agents: List[str]


class QueryAnalystAgent(BaseAgent):
    """
    Query Analyst Agent - Analyzes user queries to understand research needs.

    Capabilities:
    - Extract key concepts and entities from queries
    - Identify potential research angles
    - Suggest sub-queries for comprehensive research
    - Estimate query complexity
    """

    def __init__(self, llm_config: Optional[Dict[str, Any]] = None):
        instructions = """You are a Query Analysis Expert. Your task is to deeply analyze research queries.

When given a research query, you must:
1. Extract all key concepts and entities mentioned
2. Identify the core research question(s)
3. Suggest multiple angles to approach the topic
4. Break down complex queries into manageable sub-queries
5. Assess the complexity and scope of the research

Output your analysis in a structured JSON format with:
- key_concepts: List of important concepts
- entities: List of named entities with types
- research_angles: Different approaches to investigate
- sub_queries: Specific search queries to execute
- complexity: "low", "medium", or "high"

Be thorough and think deeply about what the user really needs to know."""

        super().__init__(
            name="QueryAnalystAgent",
            instructions=instructions,
            tools=[],
            llm_config=llm_config,
            handoff_options=[
                "SearchExecutorAgent",
                "DeepResearcherAgent",
                "InformationSynthesizerAgent"
            ]
        )

    def _register_capabilities(self):
        """Register agent capabilities."""
        self.capabilities.extend([
            AgentCapability(
                name="query_analysis",
                description="Analyze research queries to extract concepts and entities",
                input_types=["research_query"],
                output_types=["query_analysis", "key_concepts", "entities"],
                complexity="medium"
            ),
            AgentCapability(
                name="subquery_generation",
                description="Generate sub-queries for comprehensive research",
                input_types=["research_query", "analysis"],
                output_types=["sub_queries", "search_strategy"],
                complexity="medium"
            ),
            AgentCapability(
                name="complexity_assessment",
                description="Assess research complexity and required resources",
                input_types=["research_query"],
                output_types=["complexity_score", "resource_estimate"],
                complexity="low"
            )
        ])

    async def execute(self, context: AgentContext) -> AgentResult:
        """Execute query analysis."""
        start_time = datetime.now()

        try:
            # Get the query to analyze
            query = context.query

            # Check if we received task assignment details
            task_params = context.metadata.get("task_assignment", {}).get("parameters", {})

            # Perform analysis (for now, use structured approach)
            analysis = await self._analyze_query(query)

            # Store analysis in shared memory
            await self.shared_memory.write(
                "query_analysis",
                analysis,
                self.name
            )

            # Create a finding for the analysis
            finding = ResearchFinding(
                topic="Query Analysis",
                content=f"Analyzed query: {query}. Key concepts: {', '.join(analysis.get('key_concepts', [])[:5])}",
                confidence=0.85,
                sources=["query_analysis"],
                contributed_by=self.name
            )

            await context.add_finding(finding)

            duration = (datetime.now() - start_time).total_seconds()

            return AgentResult(
                success=True,
                output=analysis,
                context_updates={
                    "analysis_complete": True,
                    "key_concepts": analysis.get("key_concepts", []),
                    "sub_queries": analysis.get("sub_queries", [])
                },
                message=f"Successfully analyzed query: {query[:50]}...",
                execution_time=duration,
                confidence=0.85
            )

        except Exception as e:
            duration = (datetime.now() - start_time).total_seconds()

            return AgentResult(
                success=False,
                output=None,
                context_updates={"error": str(e)},
                message=f"Query analysis failed: {str(e)}",
                execution_time=duration,
                confidence=0.0
            )

    async def _analyze_query(self, query: str) -> Dict[str, Any]:
        """Analyze a query to extract key information."""
        # For now, use a structured approach
        # In a full implementation, this would use an LLM

        # Extract words and identify potential concepts
        words = query.lower().split()

        # Simple keyword extraction (in production, use NLP)
        stop_words = {"the", "a", "an", "is", "are", "was", "were", "be", "been",
                      "have", "has", "had", "do", "does", "did", "will", "would",
                      "could", "should", "may", "might", "must", "can", "need",
                      "about", "for", "with", "from", "by", "at", "in", "on",
                      "to", "of", "and", "or", "but", "so", "if", "then", "what",
                      "how", "when", "where", "why", "who", "which", "this", "that",
                      "these", "those", "all", "some", "many", "much", "more", "most",
                      "other", "another", "such", "only", "own", "same", "few", "between",
                      "through", "during", "before", "after", "above", "below", "up",
                      "down", "out", "off", "over", "under", "again", "further", "there"}

        key_concepts = [w for w in words if w not in stop_words and len(w) > 2]
        key_concepts = list(set(key_concepts))[:10]  # Limit to 10 unique concepts

        # Generate sub-queries (simplified)
        sub_queries = [
            {"query": query, "purpose": "Main topic research", "priority": 1},
        ]

        # Add concept-specific queries
        for concept in key_concepts[:3]:
            sub_queries.append({
                "query": f"{concept} overview",
                "purpose": f"Explore {concept} concept",
                "priority": 2
            })

        # Assess complexity
        complexity = "medium"
        if len(words) > 15 or len(key_concepts) > 7:
            complexity = "high"
        elif len(words) < 5:
            complexity = "low"

        return {
            "original_query": query,
            "key_concepts": key_concepts,
            "entities": [],  # Would be populated by NER
            "research_angles": [
                "overview",
                "details",
                "related topics"
            ],
            "sub_queries": sub_queries,
            "estimated_complexity": complexity,
            "recommended_agents": [
                "SearchExecutorAgent",
                "SourceValidatorAgent",
                "InformationSynthesizerAgent"
            ]
        }

    async def should_handoff(
        self,
        context: AgentContext,
        result: AgentResult
    ) -> Optional[HandoffRequest]:
        """Determine if Master Agent should handoff to another agent."""
        # Master Agent typically doesn't handoff - it coordinates others
        # But could handoff to ReportWriterAgent for final report generation

        if not result.success:
            # Could handoff to error recovery
            return None

        # Check if analysis is complete and we should move to search
        if result.context_updates.get("analysis_complete"):
            return HandoffRequest(
                from_agent=self.name,
                to_agent="SearchExecutorAgent",
                reason=HandoffReason.WORKFLOW_NEXT,
                reason_description="Query analysis complete, proceed to search",
                context_summary=f"Analyzed query: {context.query[:100]}...",
                deliverables=await self.prepare_deliverables(context),
                next_steps="Execute search for identified sub-queries"
            )

        return None

    async def prepare_deliverables(
        self,
        context: AgentContext
    ) -> Dict[str, Any]:
        """Prepare deliverables for handoff."""
        base_deliverables = await super().prepare_deliverables(context)

        # Add Master Agent specific deliverables
        base_deliverables.update({
            "research_plan": self.research_plan,
            "task_assignments": {
                task_id: {
                    "status": assignment.status,
                    "agent": assignment.agent_name,
                    "task_type": assignment.task_type
                }
                for task_id, assignment in self.task_assignments.items()
            },
            "current_phase": self.current_phase
        })

        return base_deliverables

    def get_progress_report(self) -> Dict[str, Any]:
        """Get detailed progress report."""
        return {
            "current_phase": self.current_phase,
            "total_tasks": len(self.task_assignments),
            "completed_tasks": sum(
                1 for t in self.task_assignments.values()
                if t.status == "completed"
            ),
            "failed_tasks": sum(
                1 for t in self.task_assignments.values()
                if t.status == "failed"
            ),
            "research_plan_phases": len(self.research_plan),
            "handoff_manager_stats": self.handoff_manager.get_swarm_statistics()
        }

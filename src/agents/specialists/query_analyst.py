"""Query Analyst Agent - Analyzes research queries and identifies key concepts."""

from typing import Dict, Any, List, Optional
from dataclasses import dataclass
import json
from datetime import datetime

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
        instructions = """你是查询分析专家。你的任务是深入分析研究查询。

当收到研究查询时，你必须：
1. 提取所有提到的关键概念和实体
2. 识别核心研究问题
3. 建议多个研究角度
4. 将复杂查询分解为可管理的子查询
5. 评估研究的复杂性和范围

以结构化 JSON 格式输出你的分析：
- key_concepts：重要概念列表
- entities：带类型的命名实体列表
- research_angles：不同的研究方法
- sub_queries：要执行的具体搜索查询
- complexity："low"（低）、"medium"（中）或 "high"（高）

要全面深入，思考用户真正需要知道什么。"""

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
        """Analyze a query using LLM to extract key information and generate sub-queries."""

        prompt = f"""
        Analyze the following research query: "{query}"

        Your task is to decompose this query into a research plan that STAYS FOCUSED on the original topic.

        1. Identify the core intent and key concepts.
        2. Generate 3-5 specific, targeted search queries to gather comprehensive information.
           - Each sub-query MUST be directly related to answering the original research query.
           - Avoid generic queries like "overview".
           - Focus on specific aspects like facts, statistics, location, dates, and controversies.
           - For "2026 World Cup Final Stadium", ask "Where is the 2026 World Cup Final stadium?", "MetLife Stadium 2026 World Cup capacity", etc.
        3. Identify potential entities (people, places, organizations) that are relevant to the query.

        CRITICAL: Every sub-query must contribute directly to answering the original research question. Do NOT generate tangential or off-topic queries.

        Output valid JSON only:
        {{
            "key_concepts": ["concept1", "concept2"],
            "entities": [{{"name": "Entity Name", "type": "Person/Place/Org", "relevance": "High"}}],
            "research_angles": ["angle1", "angle2"],
            "sub_queries": [
                {{"query": "specific search query 1", "purpose": "reason for this query - how it helps answer the original question", "priority": 1}},
                {{"query": "specific search query 2", "purpose": "reason for this query - how it helps answer the original question", "priority": 1}}
            ],
            "estimated_complexity": "low/medium/high"
        }}
        """
        
        try:
            response_text = await self._call_llm(prompt)
            
            # Clean up potential markdown formatting in response
            cleaned_text = response_text.strip()
            if cleaned_text.startswith("```json"):
                cleaned_text = cleaned_text[7:]
            if cleaned_text.endswith("```"):
                cleaned_text = cleaned_text[:-3]
            
            analysis = json.loads(cleaned_text.strip())
            analysis["original_query"] = query
            
            # Fallback if no recommended_agents (though not strictly needed by current logic)
            if "recommended_agents" not in analysis:
                analysis["recommended_agents"] = [
                    "SearchExecutorAgent",
                    "SourceValidatorAgent",
                    "InformationSynthesizerAgent"
                ]
                
            return analysis
            
        except Exception as e:
            print(f"LLM Query Analysis failed: {e}. Falling back to simple keywords.")
            # Fallback to simple keyword extraction if LLM fails
            words = query.lower().split()
            key_concepts = [w for w in words if len(w) > 3][:5]
            
            return {
                "original_query": query,
                "key_concepts": key_concepts,
                "entities": [],
                "research_angles": ["General Search"],
                "sub_queries": [
                    {"query": query, "purpose": "General search", "priority": 1}
                ],
                "estimated_complexity": "low",
                "recommended_agents": ["SearchExecutorAgent"]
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

        # Add Query Analyst specific deliverables
        base_deliverables.update({
            "query_analysis_complete": True
        })

        return base_deliverables

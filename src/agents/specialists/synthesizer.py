"""Information Synthesizer Agent - Integrates findings from multiple sources."""

import json
from typing import Dict, Any, List, Optional
from datetime import datetime
import re
from urllib.parse import urlparse

from ..base import BaseAgent, AgentResult, AgentCapability, HandoffRequest, HandoffReason
from ..context import AgentContext, ResearchFinding


class InformationSynthesizerAgent(BaseAgent):
    """
    Information Synthesizer Agent - Integrates findings from multiple sources.

    Capabilities:
    - Synthesize information from multiple sources into coherent findings
    - Identify patterns and trends across sources
    - Detect conflicts and contradictions
    - Generate structured research notes
    - Identify knowledge gaps
    """

    def __init__(self, llm_config: Optional[Dict[str, Any]] = None):
        instructions = """你是信息综合专家。你的任务是将多个来源的信息整合为连贯的发现。

当收到搜索结果和验证过的来源时，你必须：
1. 阅读并理解所有来源的信息
2. 识别来源间的共同主题、模式和趋势
3. 将相关信息综合为连贯的发现
4. 检测来源间的冲突或矛盾
5. 根据来源质量和共识评估置信水平
6. 识别需要更多信息的缺口
7. 生成结构化、组织良好的研究笔记

输出你的综合结果为：
- 关键发现：带有支持证据的主要发现
- 识别的模式：在来源间观察到的趋势
- 冲突：需要解决的任何矛盾
- 知识缺口：需要更多研究的领域
- 置信度评估：发现的整体可靠性

要客观、全面，并清楚地区分事实与解释。"""

        super().__init__(
            name="InformationSynthesizerAgent",
            instructions=instructions,
            tools=[],
            llm_config=llm_config,
            handoff_options=[
                "RedTeamAgent",
                "DeepResearcherAgent",
                "ReportWriterAgent",
                "SearchExecutorAgent"
            ]
        )

    def _register_capabilities(self):
        """Register agent capabilities."""
        self.capabilities.extend([
            AgentCapability(
                name="information_synthesis",
                description="Synthesize information from multiple sources into coherent findings",
                input_types=["source_materials", "search_results"],
                output_types=["synthesized_findings", "key_discoveries"],
                complexity="high"
            ),
            AgentCapability(
                name="pattern_identification",
                description="Identify patterns and trends across multiple sources",
                input_types=["source_collection"],
                output_types=["patterns", "trends", "correlations"],
                complexity="high"
            ),
            AgentCapability(
                name="conflict_detection",
                description="Detect conflicts and contradictions between sources",
                input_types=["source_comparison"],
                output_types=["conflicts", "inconsistencies"],
                complexity="medium"
            ),
            AgentCapability(
                name="knowledge_gap_identification",
                description="Identify gaps where more information is needed",
                input_types=["current_knowledge"],
                output_types=["knowledge_gaps", "research_recommendations"],
                complexity="medium"
            )
        ])

    async def execute(self, context: AgentContext) -> AgentResult:
        """Execute information synthesis."""
        start_time = datetime.now()

        try:
            # Get search results and validations
            search_results = await self.shared_memory.read(
                "search_results",
                self.name,
                []
            )

            validations = await self.shared_memory.read(
                "source_validations",
                self.name,
                {}
            )

            if not search_results:
                return AgentResult(
                    success=False,
                    output=None,
                    context_updates={},
                    message="No search results found to synthesize",
                    execution_time=(datetime.now() - start_time).total_seconds(),
                    confidence=0.0
                )

            # Synthesize findings - pass original query for topic grounding
            synthesis = await self._synthesize_findings(
                search_results,
                validations,
                context.query
            )

            # Store synthesis in shared memory
            await self.shared_memory.write(
                "synthesis_results",
                synthesis,
                self.name
            )

            # Create findings for each key finding
            for finding_data in synthesis.get("key_findings", []):
                finding = ResearchFinding(
                    topic=finding_data.get("topic", "Synthesis Finding"),
                    content=finding_data.get("content", ""),
                    confidence=finding_data.get("confidence", 0.7),
                    sources=finding_data.get("sources", []),
                    contributed_by=self.name,
                    metadata={
                        "synthesis_type": "key_finding",
                        "related_findings": finding_data.get("related", [])
                    }
                )
                await context.add_finding(finding)

            duration = (datetime.now() - start_time).total_seconds()

            return AgentResult(
                success=True,
                output=synthesis,
                context_updates={
                    "synthesis_complete": True,
                    "key_findings_count": len(synthesis.get("key_findings", [])),
                    "patterns_identified": len(synthesis.get("patterns", [])),
                    "knowledge_gaps": len(synthesis.get("knowledge_gaps", []))
                },
                message=f"Synthesized {len(synthesis.get('key_findings', []))} key findings from {len(search_results)} search groups",
                execution_time=duration,
                confidence=synthesis.get("overall_confidence", 0.7)
            )

        except Exception as e:
            duration = (datetime.now() - start_time).total_seconds()

            return AgentResult(
                success=False,
                output=None,
                context_updates={"error": str(e)},
                message=f"Synthesis failed: {str(e)}",
                execution_time=duration,
                confidence=0.0
            )

    async def _synthesize_findings(
        self,
        search_results: List[Dict[str, Any]],
        validations: Dict[str, Any],
        original_query: str
    ) -> Dict[str, Any]:
        """Synthesize findings from search results using LLM."""
        # Collect all snippets
        all_snippets = []
        all_sources = set()

        for group in search_results:
            for result in group.get("results", []):
                url = str(result.get("url", "")).strip()
                if url:
                    all_sources.add(url)

                snippet = result.get("snippet", "") or result.get("content", "") or ""
                if snippet:
                    all_snippets.append(f"- [{result.get('title', 'Source')}]({url}): {snippet[:400]}")

        # Limit context size
        context_text = "\n".join(all_snippets[:30]) # Limit to top 30 snippets to fit in context

        prompt = f"""
        You are a Research Synthesizer. Your sole goal is to answer the ORIGINAL RESEARCH QUERY using only the provided search results.

        ORIGINAL RESEARCH QUERY: {original_query}

        Search Results:
        {context_text}

        Your task:
        1. Extract specific, factual findings that DIRECTLY RELATE to the original query.
           - Only include findings that help answer the original research question.
           - Exclude any information that is off-topic or irrelevant.
           - Avoid generic statements like "Multiple sources say...". Instead, say "The 2026 World Cup final will be held at MetLife Stadium."
        2. Identify patterns or consensus that specifically address the original query.
        3. Note any conflicts or contradictions in the evidence related to the query.
        4. Identify knowledge gaps - what specific information is MISSING that would help answer the original query?
        5. Assess overall confidence in the findings (0.0 to 1.0), based on source quality and consensus about the query.

        CRITICAL: Stay laser-focused on the ORIGINAL RESEARCH QUERY. Do NOT synthesize information that doesn't help answer it.

        Output valid JSON only:
        {{
            "key_findings": [
                {{
                    "topic": "Brief topic related to the query",
                    "content": "Detailed factual finding that answers part of the original query.",
                    "confidence": 0.9,
                    "sources": ["url1"]
                }}
            ],
            "patterns": [
                {{"type": "consensus", "description": "All sources agree on X which relates to the query."}}
            ],
            "conflicts": [],
            "knowledge_gaps": [
                {{"description": "Missing information about X which is needed to fully answer the query.", "severity": "medium"}}
            ],
            "overall_confidence": 0.85
        }}
        """

        try:
            response_text = await self._call_llm(prompt)
            
            # Clean up JSON
            cleaned_text = response_text.strip()
            if cleaned_text.startswith("```json"):
                cleaned_text = cleaned_text[7:]
            if cleaned_text.endswith("```"):
                cleaned_text = cleaned_text[:-3]
                
            synthesis = json.loads(cleaned_text.strip())
            
            # Enrich with source summary (metadata)
            synthesis["source_summary"] = {
                "total_sources": len(all_sources),
                "credible_sources": len(all_sources), # Simplified
                "total_snippets": len(all_snippets)
            }
            
            # Fill in key_concepts from findings topics for backward compatibility
            synthesis["key_concepts"] = [f.get("topic") for f in synthesis.get("key_findings", [])]
            
            return synthesis

        except Exception as e:
            print(f"LLM Synthesis failed: {e}. Falling back to empty synthesis.")
            return {
                "key_findings": [],
                "patterns": [],
                "conflicts": [],
                "knowledge_gaps": [],
                "overall_confidence": 0.0,
                "key_concepts": [],
                "source_summary": {"total_sources": len(all_sources)}
            }

    # Removed obsolete statistical methods to keep code clean
    # _extract_key_concepts, _identify_patterns, _detect_conflicts, _identify_gaps, 
    # _generate_key_findings, _calculate_overall_confidence are no longer used.

    async def should_handoff(
        self,
        context: AgentContext,
        result: AgentResult
    ) -> Optional[HandoffRequest]:
        """Determine if synthesis should lead to red team validation."""
        if not result.success:
            return None

        # Check if red team is enabled
        enable_red_team = context.metadata.get("enable_red_team", True)

        if enable_red_team:
            # Handoff to Red Team Agent first for validation
            return HandoffRequest(
                from_agent=self.name,
                to_agent="RedTeamAgent",
                reason=HandoffReason.VALIDATION_NEEDED,
                reason_description="Synthesis complete, red team validation required",
                context_summary=f"Synthesized {len(result.output.get('key_findings', []))} key findings",
                deliverables=await self.prepare_deliverables(context),
                next_steps="Validate synthesized findings with red team analysis"
            )
        else:
            # Check if there are significant knowledge gaps
            gaps = result.output.get("knowledge_gaps", [])
            high_priority_gaps = [g for g in gaps if g.get("severity") in ["high", "medium"]]

            if len(high_priority_gaps) > 2:
                return HandoffRequest(
                    from_agent=self.name,
                    to_agent="DeepResearcherAgent",
                    reason=HandoffReason.DEEP_DIVE_REQUIRED,
                    reason_description=f"{len(high_priority_gaps)} knowledge gaps identified",
                    context_summary=f"Synthesis revealed significant knowledge gaps requiring deep research",
                    deliverables=await self.prepare_deliverables(context),
                    next_steps="Conduct deep research on identified knowledge gaps"
                )

            # Otherwise, handoff to report writer
            return HandoffRequest(
                from_agent=self.name,
                to_agent="ReportWriterAgent",
                reason=HandoffReason.WORKFLOW_NEXT,
                reason_description="Synthesis complete, generate report",
                context_summary=f"Synthesized {len(result.output.get('key_findings', []))} key findings",
                deliverables=await self.prepare_deliverables(context),
                next_steps="Generate comprehensive research report"
            )

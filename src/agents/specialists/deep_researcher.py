"""Deep Researcher Agent - Performs recursive deep research on complex topics."""

from typing import Dict, Any, List, Optional
from datetime import datetime

from ..base import BaseAgent, AgentResult, AgentCapability, HandoffRequest, HandoffReason
from ..context import AgentContext, ResearchFinding
from ...tools.crawler import CrawlerTool
from ...utils.helpers import invoke_progress_callback


class DeepResearcherAgent(BaseAgent):
    """
    Deep Researcher Agent - Performs recursive deep research on specific sub-topics.

    Capabilities:
    - Identify sub-topics requiring deep exploration
    - Execute recursive search on identified areas
    - Perform deep crawling of relevant web pages
    - Build detailed knowledge graphs
    - Generate deep dive analysis reports
    """

    def __init__(
        self,
        crawler: Optional[CrawlerTool] = None,
        llm_config: Optional[Dict[str, Any]] = None,
        max_depth: int = 2
    ):
        instructions = """你是深度研究专家。你的任务是对特定子主题进行深入探索。

当收到知识缺口或需要深入调查的领域时，你必须：
1. 识别需要深入探索的具体子主题
2. 为每个子主题制定有针对性的研究问题
3. 执行聚焦搜索以收集详细信息
4. 建立对每个子主题的详细理解
5. 识别子主题之间的关系和联系
6. 将深度探索发现综合为全面洞察

你可以递归工作——如果一个子主题揭示了更深层的问题，继续追踪。
保持深度限制以避免无限递归。

输出你的深度研究为：
- 探索的子主题：每个都有详细发现
- 关键洞察：调查中的深层发现
- 关系：子主题之间的联系
- 剩余问题：仍需要调查的内容
- 置信度：深度研究的彻底程度

要全面，不要停留在表面发现上。"""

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

        self.crawler = crawler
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
            self._emit_progress(
                context,
                "deep_research_started",
                gaps_count=len(gaps),
            )

            if not gaps:
                # No gaps to research - return success
                duration = (datetime.now() - start_time).total_seconds()
                self._emit_progress(context, "deep_research_skipped")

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
            for index, gap in enumerate(gaps[:3], start=1):  # Limit to top 3 gaps
                self._emit_progress(
                    context,
                    "deep_research_gap_started",
                    gap_index=index,
                    gap_topic=gap.get("concept", "Unknown topic"),
                )
                finding = await self._research_gap(gap, context)
                deep_findings.append(finding)
                self._emit_progress(
                    context,
                    "deep_research_gap_completed",
                    gap_index=index,
                    gap_topic=finding.get("gap_topic", "Unknown topic"),
                    confidence=finding.get("confidence", 0.0),
                )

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
            self._emit_progress(
                context,
                "deep_research_completed",
                gaps_researched=len(deep_findings),
            )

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
            self._emit_progress(context, "deep_research_failed", error=str(e))

            return AgentResult(
                success=False,
                output=None,
                context_updates={"error": str(e)},
                message=f"Deep research failed: {str(e)}",
                execution_time=duration,
                confidence=0.0
            )

    def _emit_progress(self, context: AgentContext, event: str, **payload):
        """Emit progress event if callback exists in context metadata."""
        progress_callback = context.metadata.get("progress_callback")
        if not callable(progress_callback):
            return
        progress_payload = {
            "event": event,
            "timestamp": datetime.now().isoformat(),
            "agent": self.name,
            **payload,
        }
        invoke_progress_callback(progress_callback, progress_payload)

    async def _research_gap(
        self,
        gap: Dict[str, Any],
        context: AgentContext
    ) -> Dict[str, Any]:
        """
        Research a specific knowledge gap using deep crawling.

        Args:
            gap: Knowledge gap information
            context: Agent context

        Returns:
            Deep research findings
        """
        gap_topic = gap.get("concept", "Unknown topic")
        gap_type = gap.get("type", "unknown")

        # Get search results from shared memory to find relevant URLs
        search_results = await self.shared_memory.read(
            "search_results",
            self.name,
            []
        )

        # Collect relevant URLs for this gap
        relevant_urls: List[str] = []
        topic_keywords = [gap_topic.lower()] + gap.get("related_terms", [])

        for result_group in search_results:
            results = result_group.get("results", [])
            for result in results:
                url = result.get("url", "")
                title = result.get("title", "").lower()
                snippet = result.get("snippet", "").lower()

                # Check if result is relevant to the gap topic
                has_keyword = any(
                    kw.lower() in title or kw.lower() in snippet
                    for kw in topic_keywords
                )
                if has_keyword and url:
                    relevant_urls.append(url)

        # Deduplicate URLs
        relevant_urls = list(set(relevant_urls))[:10]

        deep_crawl_results: Dict[str, Any] = {}
        crawled_content: List[str] = []
        sources: List[str] = []

        # Perform deep crawl if crawler is available
        if self.crawler and self.crawler.is_available() and relevant_urls:
            self._emit_progress(
                context,
                "deep_crawl_started",
                gap_topic=gap_topic,
                urls_count=len(relevant_urls),
            )

            try:
                # Use topic keywords for relevance filtering during deep crawl
                deep_crawl_results = await self.crawler.deep_crawl(
                    seed_urls=relevant_urls,
                    topic_keywords=topic_keywords,
                    max_depth=2,
                    max_total=15
                )

                # Extract content from successful crawls
                for url, crawl_result in deep_crawl_results.get("results", {}).items():
                    if crawl_result.success and crawl_result.content:
                        crawled_content.append(
                            f"--- {crawl_result.title or url} ---\n{crawl_result.content}"
                        )
                        sources.append(url)

                self._emit_progress(
                    context,
                    "deep_crawl_completed",
                    gap_topic=gap_topic,
                    crawled_count=deep_crawl_results.get("total_crawled", 0),
                )

            except Exception as e:
                self._emit_progress(
                    context,
                    "deep_crawl_failed",
                    gap_topic=gap_topic,
                    error=str(e),
                )

        # Generate summary based on crawled content or placeholder
        if crawled_content:
            summary = (
                f"Deep research on '{gap_topic}' conducted through crawling "
                f"{len(sources)} relevant pages. Key content extracted from: "
                f"{', '.join(url[:60] + '...' for url in sources[:3])}"
            )
            confidence = 0.8
        else:
            summary = (
                f"Research on '{gap_topic}' identified through gap analysis. "
                f"This area was flagged as having limited coverage ({gap.get('current_sources', 0)} sources). "
                f"{'Deep crawl attempted but no content retrieved.' if relevant_urls else 'No relevant URLs found for deep crawl.'}"
            )
            confidence = 0.6

        recommendations = [
            f"Conduct additional searches specifically targeting '{gap_topic}'",
            "Look for academic or expert sources on this topic",
            "Consider related concepts and synonyms"
        ]

        if len(crawled_content) < 3:
            recommendations.append(
                f"Additional crawling of more specialized sources on '{gap_topic}' may yield better results"
            )

        return {
            "gap_topic": gap_topic,
            "gap_type": gap_type,
            "summary": summary,
            "sources": sources,
            "confidence": confidence,
            "crawled_content_count": len(crawled_content),
            "deep_crawl_results": {
                "attempted": len(relevant_urls),
                "successful": len(sources),
                "total_crawled": deep_crawl_results.get("total_crawled", 0) if deep_crawl_results else 0
            },
            "recommendations": recommendations
        }

    async def should_handoff(
        self,
        context: AgentContext,
        result: AgentResult
    ) -> Optional[HandoffRequest]:
        """Determine if deep research should lead to report generation."""
        if not result.success:
            return None

        # After deep research, handoff to report writer
        return HandoffRequest(
            from_agent=self.name,
            to_agent="ReportWriterAgent",
            reason=HandoffReason.WORKFLOW_NEXT,
            reason_description="Deep research complete, generate report",
            context_summary=f"Deep researched {result.output.get('gaps_researched', 0)} knowledge gaps",
            deliverables=await self.prepare_deliverables(context),
            next_steps="Generate comprehensive research report"
        )

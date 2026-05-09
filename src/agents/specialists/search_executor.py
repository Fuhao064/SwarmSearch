"""Search Executor Agent - Executes searches across multiple sources."""

from typing import Dict, Any, List, Optional
import asyncio
import os
import logging
from datetime import datetime

from ..base import BaseAgent, AgentResult, AgentCapability, HandoffRequest, HandoffReason
from ..context import AgentContext, ResearchFinding
from ...tools.search import SearchManager, SearchResult
from ...tools.crawler import CrawlerTool
from ...utils.helpers import invoke_progress_callback

logger = logging.getLogger(__name__)


class SearchExecutorAgent(BaseAgent):
    """
    Search Executor Agent - Executes parallel searches across multiple sources.

    Capabilities:
    - Execute parallel searches on multiple sub-queries
    - Evaluate search result quality
    - Extract relevant information snippets
    - Identify areas needing deeper search
    - Optionally crawl web pages for full content
    """

    def __init__(
        self,
        search_manager: SearchManager,
        crawler: Optional[CrawlerTool] = None,
        crawl_mode: str = "auto",  # auto|always|never
        llm_config: Optional[Dict[str, Any]] = None
    ):
        instructions = """你是搜索执行专家。你的任务是执行全面的搜索。

当收到搜索任务时，你必须：
1. 对多个子查询执行并行搜索
2. 评估搜索结果的质量和相关性
3. 提取最相关的信息片段
4. 识别需要额外搜索的缺口
5. 按主题和相关性组织结果

你可以使用多个搜索工具（Tavily、Serper、百度、搜狗、DuckDuckGo）来最大化覆盖范围。
始终返回包含来源、相关性和质量元数据的结构化结果。

要全面——全面搜索是良好研究的基础。"""

        super().__init__(
            name="SearchExecutorAgent",
            instructions=instructions,
            tools=[],
            llm_config=llm_config,
            handoff_options=[
                "SourceValidatorAgent",
                "InformationSynthesizerAgent",
                "DeepResearcherAgent"
            ]
        )

        self.search_manager = search_manager
        self.crawler = crawler
        self.crawl_mode = crawl_mode

    def _register_capabilities(self):
        """Register agent capabilities."""
        self.capabilities.extend([
            AgentCapability(
                name="parallel_search",
                description="Execute parallel searches across multiple queries",
                input_types=["search_queries", "search_parameters"],
                output_types=["search_results", "result_metadata"],
                complexity="medium"
            ),
            AgentCapability(
                name="result_evaluation",
                description="Evaluate quality and relevance of search results",
                input_types=["search_results"],
                output_types=["quality_scores", "relevance_ranking"],
                complexity="low"
            ),
            AgentCapability(
                name="information_extraction",
                description="Extract relevant information snippets from search results",
                input_types=["search_results", "extraction_criteria"],
                output_types=["extracted_snippets", "source_metadata"],
                complexity="medium"
            )
        ])

    async def execute(self, context: AgentContext) -> AgentResult:
        """Execute search tasks."""
        start_time = datetime.now()

        try:
            # Get sub-queries to search
            sub_queries = await self._get_sub_queries(context)

            if not sub_queries:
                # Create a basic sub-query from the original query
                sub_queries = [{
                    "query": context.query,
                    "purpose": "Main topic research",
                    "priority": 1
                }]

            # Execute searches in parallel with concurrency limit.
            search_results: List[Any] = []
            semaphore = asyncio.Semaphore(3)

            async def _search_one(idx: int, sq: Dict[str, Any]):
                async with semaphore:
                    query_text = sq.get("query", context.query)
                    self._emit_progress(
                        context,
                        "search_subquery_started",
                        index=idx,
                        total=len(sub_queries),
                        query=query_text[:120],
                    )
                    result = await self._execute_single_search(
                        query_text,
                        sq.get("priority", 1)
                    )
                    self._emit_progress(
                        context,
                        "search_subquery_completed",
                        index=idx,
                        total=len(sub_queries),
                        query=query_text[:120],
                        result_count=len(result) if isinstance(result, list) else 0,
                    )
                    return result

            search_results = await asyncio.gather(
                *[_search_one(idx, sq) for idx, sq in enumerate(sub_queries, start=1)],
                return_exceptions=True
            )

            # Process results with optional crawling
            all_results = []
            for i, (sq, result) in enumerate(zip(sub_queries, search_results), start=1):
                if isinstance(result, Exception):
                    self._emit_progress(
                        context,
                        "search_subquery_failed",
                        index=i,
                        total=len(sub_queries),
                        query=sq.get("query", context.query)[:120],
                        error=str(result),
                    )
                    # Log error but continue with other results
                    continue

                # Enhance results with crawling
                enhanced_result = await self._enhance_results_with_crawling(result, context)

                self._emit_progress(
                    context,
                    "search_subquery_completed",
                    index=i,
                    total=len(sub_queries),
                    query=sq.get("query", context.query)[:120],
                    result_count=len(enhanced_result),
                )
                all_results.append({
                    "sub_query": sq,
                    "results": [self._search_result_to_dict(r) for r in enhanced_result],
                    "result_count": len(enhanced_result)
                })

            # Store results in shared memory
            await self.shared_memory.write(
                "search_results",
                all_results,
                self.name
            )

            # Create finding
            total_results = sum(r["result_count"] for r in all_results)
            finding = ResearchFinding(
                topic="Search Results",
                content=f"Executed {len(sub_queries)} searches, found {total_results} total results",
                confidence=0.8,
                sources=[r["sub_query"].get("query", "") for r in all_results],
                contributed_by=self.name
            )

            await context.add_finding(finding)

            duration = (datetime.now() - start_time).total_seconds()

            return AgentResult(
                success=True,
                output={
                    "search_count": len(sub_queries),
                    "total_results": total_results,
                    "search_details": all_results
                },
                context_updates={
                    "searches_completed": len(sub_queries),
                    "total_results": total_results,
                    "search_results_available": True
                },
                message=f"Executed {len(sub_queries)} searches, found {total_results} results",
                execution_time=duration,
                confidence=0.8
            )

        except Exception as e:
            duration = (datetime.now() - start_time).total_seconds()

            return AgentResult(
                success=False,
                output=None,
                context_updates={"error": str(e)},
                message=f"Search execution failed: {str(e)}",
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

    async def _get_sub_queries(self, context: AgentContext) -> List[Dict[str, Any]]:
        """Get sub-queries from shared memory or create default."""
        # Try to get analysis from shared memory
        analysis = await self.shared_memory.read(
            "query_analysis",
            self.name,
            None
        )

        if analysis and "sub_queries" in analysis:
            return analysis["sub_queries"]

        # Return default based on original query
        return [{
            "query": context.query,
            "purpose": "Main topic research",
            "priority": 1
        }]

    async def _execute_single_search(
        self,
        query: str,
        priority: int
    ) -> List[SearchResult]:
        """Execute a single search."""
        try:
            num_results = 5 if priority <= 2 else 3

            # Use a generous safety timeout; the tool handles its own timeout.
            timeout_seconds = float(os.getenv("SEARCH_AGENT_TIMEOUT", "60"))
            preferred_tool = os.getenv("SEARCH_PREFERRED_TOOL", "baidu").strip().lower()
            results = await asyncio.wait_for(
                self.search_manager.search(
                    query=query,
                    num_results=num_results,
                    preferred_tool=preferred_tool or None
                ),
                timeout=timeout_seconds
            )

            return results

        except asyncio.TimeoutError:
            logger.warning("Search timeout for query '%s' (%.0fs)", query, timeout_seconds)
            return []
        except Exception as e:
            logger.error("Search error for query '%s': %s", query, e)
            return []

    def _search_result_to_dict(self, result: SearchResult) -> Dict[str, Any]:
        """Convert SearchResult to dictionary."""
        import re
        import html

        def clean_html(text: str) -> str:
            """Remove HTML tags and decode entities."""
            if not text:
                return text
            # 移除script和style标签及其内容
            text = re.sub(r'(?is)<(script|style)[^>]*>.*?</\1>', ' ', text)
            # 移除所有HTML标签
            text = re.sub(r'(?is)<[^>]+>', ' ', text)
            # 解码HTML实体
            text = html.unescape(text)
            # 规范化空白
            text = re.sub(r'\s+', ' ', text).strip()
            return text

        snippet = (result.snippet or "").strip()
        content = (result.content or "").strip()
        title = (result.title or "").strip()

        # 清洗可能包含的HTML内容
        snippet = clean_html(snippet)
        content = clean_html(content)
        title = clean_html(title)

        if not snippet:
            snippet = content[:280] if content else (title or "No summary available.")
        if not content:
            content = snippet

        return {
            "title": title or "Untitled Result",
            "url": result.url,
            "snippet": snippet,
            "content": content,
            "source_type": result.source_type,
            "relevance_score": result.relevance_score,
            "crawled": result.crawled,
            "crawl_success": result.crawl_success,
            "crawl_method": result.crawl_method,
            "crawl_error": result.crawl_error,
            "crawl_metadata": result.crawl_metadata
        }

    async def _enhance_results_with_crawling(self, results: List[SearchResult], context: AgentContext) -> List[SearchResult]:
        """
        Enhance search results by crawling web pages for full content.

        Args:
            results: List of search results
            context: Agent context

        Returns:
            Enhanced search results with crawled content
        """
        if not self.crawler or not self.crawler.is_available():
            return results

        if self.crawl_mode == "never":
            return results

        # Determine which URLs to crawl
        urls_to_crawl: List[str] = []
        for result in results:
            # In auto mode: only crawl if content is missing or is just the snippet
            if self.crawl_mode == "auto":
                has_content = result.content and len(result.content) > len(result.snippet) + 100
                if has_content:
                    continue
            # In always mode: crawl everything (that should be crawled)
            if self.crawler.should_crawl_url(result.url):
                urls_to_crawl.append(result.url)

        if not urls_to_crawl:
            return results

        self._emit_progress(
            context,
            "crawl_started",
            urls_count=len(urls_to_crawl),
        )

        # Crawl URLs
        crawl_results = await self.crawler.crawl_urls(
            urls_to_crawl,
            max_urls=len(urls_to_crawl),
            progress_callback=lambda url, completed, total: self._emit_progress(
                context,
                "crawl_progress",
                url=url[:80],
                completed=completed,
                total=total,
            )
        )

        # Update results with crawl data
        crawl_map = {cr.url: cr for cr in crawl_results}
        enhanced_results = []
        crawl_success_count = 0

        for result in results:
            crawl_result = crawl_map.get(result.url)
            if crawl_result:
                result.crawled = True
                result.crawl_success = crawl_result.success
                result.crawl_method = crawl_result.metadata.get("source", "crawl4ai") if crawl_result.success else None
                result.crawl_error = crawl_result.error
                result.crawl_metadata = crawl_result.metadata

                if crawl_result.success and crawl_result.content:
                    result.content = crawl_result.content
                    crawl_success_count += 1
                elif crawl_result.snippet and not result.content:
                    result.content = crawl_result.snippet

            enhanced_results.append(result)

        self._emit_progress(
            context,
            "crawl_completed",
            attempted=len(crawl_results),
            successful=crawl_success_count,
        )

        return enhanced_results

    async def should_handoff(
        self,
        context: AgentContext,
        result: AgentResult
    ) -> Optional[HandoffRequest]:
        """Determine if search results should be validated."""
        if not result.success:
            return None

        # Always handoff to validator after search
        return HandoffRequest(
            from_agent=self.name,
            to_agent="SourceValidatorAgent",
            reason=HandoffReason.VALIDATION_NEEDED,
            reason_description="Validate search result sources",
            context_summary=f"Completed {result.output.get('search_count', 0)} searches",
            deliverables=await self.prepare_deliverables(context),
            next_steps="Validate source credibility and extract reliable information"
        )

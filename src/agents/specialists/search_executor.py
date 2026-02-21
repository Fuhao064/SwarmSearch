"""Search Executor Agent - Executes searches across multiple sources."""

from typing import Dict, Any, List, Optional
import asyncio
from datetime import datetime

from ..base import BaseAgent, AgentResult, AgentCapability, HandoffRequest, HandoffReason
from ..context import AgentContext, ResearchFinding
from ...tools.search import SearchManager, SearchResult


class SearchExecutorAgent(BaseAgent):
    """
    Search Executor Agent - Executes parallel searches across multiple sources.

    Capabilities:
    - Execute parallel searches on multiple sub-queries
    - Evaluate search result quality
    - Extract relevant information snippets
    - Identify areas needing deeper search
    """

    def __init__(
        self,
        search_manager: SearchManager,
        llm_config: Optional[Dict[str, Any]] = None
    ):
        instructions = """You are a Search Execution Expert. Your task is to execute comprehensive searches.

When given search tasks, you must:
1. Execute parallel searches across multiple sub-queries
2. Evaluate the quality and relevance of search results
3. Extract the most relevant information snippets
4. Identify gaps where additional search is needed
5. Organize results by topic and relevance

You have access to multiple search tools (Tavily, Serper) to maximize coverage.
Always return structured results with metadata about source, relevance, and quality.

Be thorough - comprehensive search is the foundation of good research."""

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

            # Execute searches in parallel
            search_tasks = []
            for sq in sub_queries:
                task = self._execute_single_search(
                    sq.get("query", context.query),
                    sq.get("priority", 1)
                )
                search_tasks.append(task)

            # Wait for all searches to complete
            search_results = await asyncio.gather(*search_tasks, return_exceptions=True)

            # Process results
            all_results = []
            for i, (sq, result) in enumerate(zip(sub_queries, search_results)):
                if isinstance(result, Exception):
                    # Log error but continue with other results
                    continue

                all_results.append({
                    "sub_query": sq,
                    "results": [self._search_result_to_dict(r) for r in result],
                    "result_count": len(result)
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
            # Determine number of results based on priority
            num_results = 5 if priority <= 2 else 3

            # Execute search
            results = await self.search_manager.search(query, num_results)

            return results

        except Exception as e:
            # Log error and return empty list
            print(f"Search error for query '{query}': {e}")
            return []

    def _search_result_to_dict(self, result: SearchResult) -> Dict[str, Any]:
        """Convert SearchResult to dictionary."""
        return {
            "title": result.title,
            "url": result.url,
            "snippet": result.snippet,
            "content": result.content,
            "source_type": result.source_type,
            "relevance_score": result.relevance_score
        }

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

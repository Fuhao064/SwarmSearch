"""Search execution node for SwarmSearch."""

from typing import List
import asyncio

from ..models.state import SubQuery, SearchResult, ResearchState
from ..tools.search import SearchManager


class SearchExecutor:
    """Executes searches for sub-queries."""

    def __init__(self, search_manager: SearchManager):
        self.search_manager = search_manager

    async def search(
        self,
        sub_query: SubQuery,
        num_results: int = 5
    ) -> List[SearchResult]:
        """
        Execute search for a sub-query.

        Args:
            sub_query: The sub-query to search
            num_results: Number of results to return

        Returns:
            List of search results
        """
        try:
            results = await self.search_manager.search(
                query=sub_query.query,
                num_results=num_results
            )
            return results
        except Exception as e:
            print(f"Search error for query '{sub_query.query}': {e}")
            return []

    async def search_batch(
        self,
        sub_queries: List[SubQuery],
        num_results: int = 5
    ) -> List[SubQuery]:
        """
        Execute searches for multiple sub-queries concurrently.

        Args:
            sub_queries: List of sub-queries to search
            num_results: Number of results per query

        Returns:
            Updated sub-queries with results
        """
        tasks = []
        for sq in sub_queries:
            task = self.search(sq, num_results)
            tasks.append(task)

        results_list = await asyncio.gather(*tasks, return_exceptions=True)

        updated_queries = []
        for sq, results in zip(sub_queries, results_list):
            if isinstance(results, Exception):
                print(f"Search failed for '{sq.query}': {results}")
                sq.results = []
            else:
                sq.results = results
            sq.completed = True
            updated_queries.append(sq)

        return updated_queries

    async def execute(self, state: ResearchState) -> ResearchState:
        """
        Execute search for all active queries in state.

        Args:
            state: Current research state

        Returns:
            Updated state with search results
        """
        if not state.active_queries:
            print("No active queries to search.")
            return state

        print(f"Searching {len(state.active_queries)} sub-queries...")

        updated_queries = await self.search_batch(state.active_queries)

        # Update sub_queries in state
        for updated_sq in updated_queries:
            for i, sq in enumerate(state.sub_queries):
                if sq.query == updated_sq.query:
                    state.sub_queries[i] = updated_sq
                    break

        # Clear active queries
        state.active_queries = []

        total_results = sum(len(sq.results) for sq in updated_queries)
        print(f"Search completed. Found {total_results} results.")

        return state

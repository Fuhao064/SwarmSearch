"""Search tools for SwarmSearch."""

import os
import asyncio
from typing import List, Optional, Dict, Any
from dataclasses import dataclass
import aiohttp


@dataclass
class SearchResult:
    """Search result data class."""
    title: str
    url: str
    snippet: str
    content: Optional[str] = None
    source_type: str = "web"
    relevance_score: float = 0.0


class BaseSearchTool:
    """Base class for search tools."""

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key
        self._session: Optional[aiohttp.ClientSession] = None

    async def _get_session(self) -> aiohttp.ClientSession:
        """Get or create aiohttp session."""
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
        return self._session

    async def close(self):
        """Close the session."""
        if self._session and not self._session.closed:
            await self._session.close()

    async def search(self, query: str, num_results: int = 5) -> List[SearchResult]:
        """Perform search. Must be implemented by subclasses."""
        raise NotImplementedError


class TavilySearchTool(BaseSearchTool):
    """Tavily search API integration."""

    API_URL = "https://api.tavily.com/search"

    def __init__(self, api_key: Optional[str] = None):
        super().__init__(api_key)
        self.api_key = api_key or os.getenv("TAVILY_API_KEY")
        if not self.api_key:
            raise ValueError("Tavily API key is required. Set TAVILY_API_KEY environment variable.")

    async def search(self, query: str, num_results: int = 5) -> List[SearchResult]:
        """Perform Tavily search."""
        session = await self._get_session()

        payload = {
            "api_key": self.api_key,
            "query": query,
            "search_depth": "advanced",
            "include_answer": True,
            "include_raw_content": True,
            "max_results": num_results
        }

        try:
            async with session.post(self.API_URL, json=payload) as response:
                response.raise_for_status()
                data = await response.json()

                results = []
                for item in data.get("results", []):
                    result = SearchResult(
                        title=item.get("title", ""),
                        url=item.get("url", ""),
                        snippet=item.get("content", ""),
                        content=item.get("raw_content"),
                        source_type="web",
                        relevance_score=item.get("score", 0.0)
                    )
                    results.append(result)

                return results

        except aiohttp.ClientError as e:
            print(f"Tavily search error: {e}")
            return []


class SerperSearchTool(BaseSearchTool):
    """Serper (Google Search) API integration."""

    API_URL = "https://google.serper.dev/search"

    def __init__(self, api_key: Optional[str] = None):
        super().__init__(api_key)
        self.api_key = api_key or os.getenv("SERPER_API_KEY")
        if not self.api_key:
            raise ValueError("Serper API key is required. Set SERPER_API_KEY environment variable.")

    async def search(self, query: str, num_results: int = 5) -> List[SearchResult]:
        """Perform Serper search."""
        session = await self._get_session()

        headers = {
            "X-API-KEY": self.api_key,
            "Content-Type": "application/json"
        }

        payload = {
            "q": query,
            "num": num_results
        }

        try:
            async with session.post(self.API_URL, headers=headers, json=payload) as response:
                response.raise_for_status()
                data = await response.json()

                results = []
                # Process organic results
                for item in data.get("organic", []):
                    result = SearchResult(
                        title=item.get("title", ""),
                        url=item.get("link", ""),
                        snippet=item.get("snippet", ""),
                        content=item.get("snippet", ""),
                        source_type="web",
                        relevance_score=0.8
                    )
                    results.append(result)

                return results

        except aiohttp.ClientError as e:
            print(f"Serper search error: {e}")
            return []


class SearchManager:
    """Manager for handling multiple search tools."""

    def __init__(self):
        self.tools: Dict[str, BaseSearchTool] = {}
        self._init_tools()

    def _init_tools(self):
        """Initialize available search tools."""
        # Try to initialize Tavily
        try:
            tavily = TavilySearchTool()
            self.tools["tavily"] = tavily
            print("Tavily search tool initialized.")
        except ValueError:
            print("Tavily API key not found, skipping Tavily initialization.")

        # Try to initialize Serper
        try:
            serper = SerperSearchTool()
            self.tools["serper"] = serper
            print("Serper search tool initialized.")
        except ValueError:
            print("Serper API key not found, skipping Serper initialization.")

    async def search(
        self,
        query: str,
        num_results: int = 5,
        preferred_tool: Optional[str] = None
    ) -> List[SearchResult]:
        """
        Perform search using available tools.

        Args:
            query: Search query
            num_results: Number of results to return
            preferred_tool: Preferred search tool (tavily/serper)

        Returns:
            List of search results
        """
        if not self.tools:
            raise RuntimeError("No search tools available. Please set TAVILY_API_KEY or SERPER_API_KEY.")

        # Determine which tool to use
        tool_name = preferred_tool
        if tool_name not in self.tools:
            # Use first available tool
            tool_name = list(self.tools.keys())[0]

        tool = self.tools[tool_name]
        return await tool.search(query, num_results)

    async def search_all(
        self,
        query: str,
        num_results: int = 5
    ) -> Dict[str, List[SearchResult]]:
        """
        Search using all available tools.

        Returns:
            Dictionary mapping tool names to search results
        """
        results = {}
        for name, tool in self.tools.items():
            results[name] = await tool.search(query, num_results)
        return results

    async def close(self):
        """Close all search tools."""
        for tool in self.tools.values():
            await tool.close()

"""Search tools for SwarmSearch."""

import os
import asyncio
from typing import List, Optional, Dict, Any
from dataclasses import dataclass
import aiohttp

try:
    from ddgs import DDGS
    DUCKDUCKGO_AVAILABLE = True
except ImportError:
    try:
        from duckduckgo_search import DDGS
        DUCKDUCKGO_AVAILABLE = True
    except ImportError:
        DUCKDUCKGO_AVAILABLE = False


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


class DuckDuckGoSearchTool(BaseSearchTool):
    """DuckDuckGo search integration (free, no API key required)."""

    def __init__(self, api_key: Optional[str] = None):
        super().__init__(api_key)
        if not DUCKDUCKGO_AVAILABLE:
            raise ValueError(
                "ddgs package not installed. "
                "Install it with: pip install ddgs"
            )

    async def search(self, query: str, num_results: int = 5) -> List[SearchResult]:
        """Perform DuckDuckGo search."""
        try:
            # Run synchronous DDGS in thread pool to keep it async
            loop = asyncio.get_event_loop()

            def _search():
                with DDGS() as ddgs:
                    return list(ddgs.text(query=query, max_results=num_results))

            items = await loop.run_in_executor(None, _search)

            results = []
            for item in items:
                result = SearchResult(
                    title=item.get("title", ""),
                    url=item.get("href", ""),
                    snippet=item.get("body", ""),
                    content=item.get("body", ""),
                    source_type="web",
                    relevance_score=0.7
                )
                results.append(result)

            return results

        except Exception as e:
            print(f"DuckDuckGo search error: {e}")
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

        # Try to initialize DuckDuckGo (no API key needed)
        try:
            duckduckgo = DuckDuckGoSearchTool()
            self.tools["duckduckgo"] = duckduckgo
            print("DuckDuckGo search tool initialized.")
        except ValueError as e:
            print(f"DuckDuckGo not available: {e}")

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
            preferred_tool: Preferred search tool (tavily/serper/duckduckgo)

        Returns:
            List of search results
        """
        if not self.tools:
            raise RuntimeError(
                "No search tools available. "
                "Please set TAVILY_API_KEY or SERPER_API_KEY, "
                "or install duckduckgo-search for free search."
            )

        # Determine which tool to use
        tool_name = preferred_tool
        if tool_name not in self.tools:
            # Prefer DuckDuckGo if available, otherwise use first available tool
            if "duckduckgo" in self.tools:
                tool_name = "duckduckgo"
            else:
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

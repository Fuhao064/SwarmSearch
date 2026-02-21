"""Search tools for SwarmSearch."""

import os
import asyncio
import urllib.parse
import socket
from functools import wraps
from typing import List, Optional, Dict, Any, Callable, TypeVar
from dataclasses import dataclass, field
import aiohttp

T = TypeVar('T')


def async_retry(
    retries: int = 3,
    delay: float = 1.0,
    backoff: float = 2.0,
    exceptions: tuple = (aiohttp.ClientError, asyncio.TimeoutError)
):
    """
    Async retry decorator for handling transient network errors.

    Args:
        retries: Maximum number of retries
        delay: Initial delay between retries (seconds)
        backoff: Multiplier for delay after each retry
        exceptions: Tuple of exceptions to catch and retry
    """
    def decorator(func: Callable[..., asyncio.Future[T]]) -> Callable[..., asyncio.Future[T]]:
        @wraps(func)
        async def wrapper(*args: Any, **kwargs: Any) -> T:
            last_exception = None
            current_delay = delay

            for attempt in range(retries + 1):
                try:
                    return await func(*args, **kwargs)
                except exceptions as e:
                    last_exception = e
                    if attempt >= retries:
                        print(f"Final attempt {attempt + 1} failed, giving up: {e}")
                        raise
                    print(f"Attempt {attempt + 1} failed: {e}, retrying in {current_delay:.1f}s...")
                    await asyncio.sleep(current_delay)
                    current_delay *= backoff

            # This line should never be reached due to the raise above
            raise last_exception

        return wrapper
    return decorator


# DNS resolver helper for Windows compatibility
def _configure_aiohttp_session() -> aiohttp.ClientSession:
    """Create an aiohttp session with DNS configuration for Windows compatibility."""
    # Use a custom connector with DNS settings
    connector = None

    if os.name == 'nt':  # Windows
        try:
            # Create a TCPConnector with DNS resolver configuration
            # This helps with DNS resolution issues on Windows
            connector = aiohttp.TCPConnector(
                ttl_dns_cache=300,  # 5 minutes DNS cache
                use_dns_cache=True,
                family=socket.AF_INET,  # Prefer IPv4 for better compatibility
                limit=10,
                limit_per_host=5,
                force_close=False,
                enable_cleanup_closed=True
            )
        except Exception:
            # Fall back to default connector if custom fails
            connector = None

    if connector:
        return aiohttp.ClientSession(connector=connector)
    return aiohttp.ClientSession()


@dataclass
class SearchResult:
    """Search result data class."""
    title: str
    url: str
    snippet: str
    content: Optional[str] = None
    source_type: str = "web"
    relevance_score: float = 0.0
    # Crawler metadata
    crawled: bool = False
    crawl_success: bool = False
    crawl_error: Optional[str] = None
    crawl_metadata: Dict[str, Any] = field(default_factory=dict)


class BaseSearchTool:
    """Base class for search tools."""

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key
        self._session: Optional[aiohttp.ClientSession] = None

    async def _get_session(self) -> aiohttp.ClientSession:
        """Get or create aiohttp session."""
        if self._session is None or self._session.closed:
            self._session = _configure_aiohttp_session()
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

    @async_retry(retries=2, delay=1.0)
    async def search(self, query: str, num_results: int = 5) -> List[SearchResult]:
        """Perform Tavily search."""
        session = await self._get_session()
        timeout_seconds = int(float(os.getenv("SEARCH_TIMEOUT", "30")))

        payload = {
            "api_key": self.api_key,
            "query": query,
            "search_depth": "advanced",
            "include_answer": True,
            "include_raw_content": True,
            "max_results": num_results
        }

        try:
            async with session.post(
                self.API_URL,
                json=payload,
                timeout=aiohttp.ClientTimeout(total=timeout_seconds)
            ) as response:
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

    @async_retry(retries=2, delay=1.0)
    async def search(self, query: str, num_results: int = 5) -> List[SearchResult]:
        """Perform Serper search."""
        session = await self._get_session()
        timeout_seconds = int(float(os.getenv("SEARCH_TIMEOUT", "30")))

        headers = {
            "X-API-KEY": self.api_key,
            "Content-Type": "application/json"
        }

        payload = {
            "q": query,
            "num": num_results
        }

        try:
            async with session.post(
                self.API_URL,
                headers=headers,
                json=payload,
                timeout=aiohttp.ClientTimeout(total=timeout_seconds)
            ) as response:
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

    API_URL = "https://api.duckduckgo.com/"

    def __init__(self, api_key: Optional[str] = None):
        super().__init__(api_key)

    @async_retry(retries=3, delay=1.5, exceptions=(asyncio.TimeoutError, aiohttp.ClientError))
    async def search(self, query: str, num_results: int = 5) -> List[SearchResult]:
        """Perform DuckDuckGo search using direct HTTP API."""
        session = await self._get_session()
        timeout_seconds = int(float(os.getenv("SEARCH_TIMEOUT", "15")))

        params = {
            "q": query,
            "format": "json",
            "no_html": "1",
            "skip_disambig": "1"
        }

        try:
            async with session.get(
                self.API_URL,
                params=params,
                timeout=aiohttp.ClientTimeout(
                    total=timeout_seconds,
                    connect=5,
                    sock_read=10
                )
            ) as response:
                response.raise_for_status()
                data = await response.json()

                results = []

                # Process Abstract (main result)
                abstract_text = data.get("Abstract", "")
                abstract_url = data.get("AbstractURL", "")
                abstract_source = data.get("AbstractSource", "")

                if abstract_text and abstract_url:
                    results.append(SearchResult(
                        title=abstract_source or "Abstract",
                        url=abstract_url,
                        snippet=abstract_text,
                        content=abstract_text,
                        source_type="abstract",
                        relevance_score=0.9
                    ))

                # Process Related Topics
                related_topics = data.get("RelatedTopics", [])
                for topic in related_topics[:num_results]:
                    # Skip category topics (those with "Topics" key)
                    if "Topics" in topic:
                        continue

                    text = topic.get("Text", "")
                    first_url = topic.get("FirstURL", "")
                    icon = topic.get("Icon", {})

                    if text and first_url:
                        # Extract title from text if possible (format: "Title - Description")
                        if " - " in text:
                            title, snippet = text.split(" - ", 1)
                        else:
                            title = text[:60] + "..." if len(text) > 60 else text
                            snippet = text

                        results.append(SearchResult(
                            title=title,
                            url=first_url,
                            snippet=snippet,
                            content=snippet,
                            source_type="web",
                            relevance_score=0.7
                        ))

                        if len(results) >= num_results:
                            break

                # Process Results (if any)
                if len(results) < num_results:
                    results_data = data.get("Results", [])
                    for result in results_data:
                        text = result.get("Text", "")
                        first_url = result.get("FirstURL", "")

                        if text and first_url:
                            if " - " in text:
                                title, snippet = text.split(" - ", 1)
                            else:
                                title = text[:60] + "..." if len(text) > 60 else text
                                snippet = text

                            results.append(SearchResult(
                                title=title,
                                url=first_url,
                                snippet=snippet,
                                content=snippet,
                                source_type="web",
                                relevance_score=0.6
                            ))

                            if len(results) >= num_results:
                                break

                return results[:num_results]

        except asyncio.TimeoutError:
            print(f"DuckDuckGo search timeout: timed out after {timeout_seconds}s")
            return []
        except aiohttp.ClientError as e:
            print(f"DuckDuckGo search error: {e}")
            return []
        except Exception as e:
            print(f"DuckDuckGo search unexpected error: {e}")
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
        except Exception as e:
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
                "or use DuckDuckGo (free, no API key required)."
            )

        # Build fallback order:
        # 1) preferred tool (if available)
        # 2) default priority tools
        # 3) any remaining tools
        fallback_order: List[str] = []
        if preferred_tool in self.tools:
            fallback_order.append(preferred_tool)

        for name in ["tavily", "serper", "duckduckgo"]:
            if name in self.tools and name not in fallback_order:
                fallback_order.append(name)

        for name in self.tools.keys():
            if name not in fallback_order:
                fallback_order.append(name)

        # Try each provider until one returns results.
        for idx, tool_name in enumerate(fallback_order):
            tool = self.tools[tool_name]
            try:
                results = await tool.search(query, num_results)
            except Exception as e:  # pragma: no cover - defensive
                print(f"Search tool '{tool_name}' raised error: {e}")
                results = []

            if results:
                if idx > 0:
                    print(f"Search fallback succeeded with '{tool_name}'.")
                return results

            if idx < len(fallback_order) - 1:
                print(f"Search tool '{tool_name}' returned no results, trying next provider...")

        return []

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

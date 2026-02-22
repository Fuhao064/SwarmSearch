"""Search tools for SwarmSearch."""

import os
import asyncio
import urllib.parse
import socket
import re
import html
import json
from functools import wraps
from typing import List, Optional, Dict, Any, Callable, TypeVar
from dataclasses import dataclass, field
from urllib.parse import urlparse
import aiohttp

T = TypeVar('T')


DEFAULT_SEARCH_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    "Connection": "keep-alive",
}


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
    trust_env = os.getenv("AIOHTTP_TRUST_ENV", "true").lower() == "true"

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
        return aiohttp.ClientSession(connector=connector, trust_env=trust_env)
    return aiohttp.ClientSession(trust_env=trust_env)


def _decode_html_body(raw: bytes, charset: Optional[str]) -> str:
    """Decode HTML bytes with resilient fallbacks for CN websites."""
    candidates = [charset, "utf-8", "gb18030", "gbk"]
    for encoding in candidates:
        if not encoding:
            continue
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="ignore")


def _clean_html_text(value: str) -> str:
    """Remove tags and normalize whitespace."""
    text = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", value)
    text = re.sub(r"(?is)<[^>]+>", " ", text)
    text = html.unescape(text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _is_likely_navigation_text(title: str) -> bool:
    normalized = title.strip().lower()
    if not normalized:
        return True

    blocked_tokens = (
        "返回首页",
        "意见反馈",
        "免责声明",
        "企业推广",
        "关于搜狗",
        "登录",
        "注册",
        "帮助",
        "setting",
        "feedback",
    )
    return any(token in normalized for token in blocked_tokens)


def _extract_results_from_anchors(
    page_html: str,
    num_results: int,
    source_type: str,
    relevance_score: float = 0.65,
    blocked_domains: Optional[List[str]] = None,
) -> List["SearchResult"]:
    """Extract generic search results from anchor tags."""
    blocked_domains = blocked_domains or []
    anchor_pattern = re.compile(
        r'<a\b[^>]*href=["\'](?P<url>https?://[^"\']+)["\'][^>]*>(?P<title>.*?)</a>',
        re.IGNORECASE | re.DOTALL,
    )

    results: List[SearchResult] = []
    seen_urls = set()
    for match in anchor_pattern.finditer(page_html):
        url = html.unescape(match.group("url")).strip()
        if not url or url in seen_urls:
            continue

        domain = urlparse(url).netloc.lower()
        if any(blocked in domain for blocked in blocked_domains):
            continue

        title = _clean_html_text(match.group("title"))
        if len(title) < 3 or _is_likely_navigation_text(title):
            continue

        # Use nearby context as snippet, then fall back to title.
        context = page_html[match.end(): match.end() + 450]
        snippet = _clean_html_text(context)[:220]
        if not snippet:
            snippet = title

        seen_urls.add(url)
        results.append(
            SearchResult(
                title=title[:120],
                url=url,
                snippet=snippet,
                content=snippet,
                source_type=source_type,
                relevance_score=relevance_score,
            )
        )

        if len(results) >= num_results:
            break

    return results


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
    crawl_fallback: bool = False  # 与 crawl_success 保持同步，向后兼容
    crawl_error: Optional[str] = None
    crawl_metadata: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        """确保 crawl_fallback 与 crawl_success 同步。"""
        # 如果只设置了其中一个，同步它们
        if self.crawl_success and not self.crawl_fallback:
            self.crawl_fallback = self.crawl_success
        if self.crawl_fallback and not self.crawl_success:
            self.crawl_success = self.crawl_fallback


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
                    # 清洗raw_content中的HTML标签
                    raw_content = item.get("raw_content")
                    if raw_content:
                        raw_content = _clean_html_text(raw_content)

                    result = SearchResult(
                        title=item.get("title", ""),
                        url=item.get("url", ""),
                        snippet=item.get("content", ""),
                        content=raw_content,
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
                data = await response.json(content_type=None)
                if not isinstance(data, dict):
                    return []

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


class BaiduSearchTool(BaseSearchTool):
    """Baidu web search integration (free, no API key required)."""

    API_URL = "http://www.baidu.com/s"

    def __init__(self, api_key: Optional[str] = None):
        super().__init__(api_key)
        self._langchain_wrapper = None
        self._init_langchain_wrapper()

    def _init_langchain_wrapper(self) -> None:
        """
        Try old langchain-community Baidu wrapper first.

        Recent langchain-community versions no longer include this wrapper,
        so we gracefully fall back to direct HTTP scraping.
        """
        use_wrapper = os.getenv("BAIDU_USE_LANGCHAIN_WRAPPER", "true").lower() == "true"
        if not use_wrapper:
            return

        candidate_paths = (
            ("langchain_community.utilities", "BaiduSearchAPIWrapper"),
            ("langchain.utilities", "BaiduSearchAPIWrapper"),
        )
        for module_name, class_name in candidate_paths:
            try:
                module = __import__(module_name, fromlist=[class_name])
                wrapper_cls = getattr(module, class_name)
                self._langchain_wrapper = wrapper_cls()
                print(f"Baidu wrapper enabled via {module_name}.{class_name}.")
                return
            except Exception:
                continue

    def _parse_with_langchain(self, query: str, num_results: int) -> List[SearchResult]:
        if not self._langchain_wrapper:
            return []

        try:
            raw_items = self._langchain_wrapper.results(query, num_results)
        except Exception:
            try:
                raw = self._langchain_wrapper.run(query)
                if isinstance(raw, str) and raw.strip():
                    return [
                        SearchResult(
                            title=f"Baidu: {query}",
                            url="https://www.baidu.com/",
                            snippet=raw[:240],
                            content=raw[:240],
                            source_type="baidu",
                            relevance_score=0.55,
                        )
                    ]
            except Exception:
                return []
            return []

        if not isinstance(raw_items, list):
            return []

        results: List[SearchResult] = []
        for item in raw_items:
            if not isinstance(item, dict):
                continue
            url = str(item.get("link") or item.get("url") or "").strip()
            title = str(item.get("title") or "").strip()
            snippet = str(item.get("snippet") or item.get("content") or "").strip()
            if not url or not title:
                continue
            if not snippet:
                snippet = title
            results.append(
                SearchResult(
                    title=title[:120],
                    url=url,
                    snippet=snippet[:240],
                    content=snippet[:240],
                    source_type="baidu",
                    relevance_score=0.7,
                )
            )
            if len(results) >= num_results:
                break

        return results

    @async_retry(retries=2, delay=1.0, exceptions=(asyncio.TimeoutError, aiohttp.ClientError))
    async def search(self, query: str, num_results: int = 5) -> List[SearchResult]:
        """Perform Baidu search."""
        if self._langchain_wrapper:
            wrapped_results = await asyncio.to_thread(self._parse_with_langchain, query, num_results)
            if wrapped_results:
                return wrapped_results

        session = await self._get_session()
        timeout_seconds = int(float(os.getenv("SEARCH_TIMEOUT", "15")))
        params = {
            "wd": query,
            "rn": max(1, min(num_results, 20)),
            "ie": "utf-8",
            "tn": "baidurt",
        }

        try:
            async with session.get(
                self.API_URL,
                params=params,
                headers=DEFAULT_SEARCH_HEADERS,
                allow_redirects=True,
                timeout=aiohttp.ClientTimeout(total=timeout_seconds),
            ) as response:
                response.raise_for_status()
                raw_html = await response.read()
                page_html = _decode_html_body(raw_html, response.charset)

                if "百度安全验证" in page_html or "网络不给力，请稍后重试" in page_html:
                    print("Baidu search blocked by anti-bot verification.")
                    return []

                # Prefer direct result entries from data-tools when available.
                results: List[SearchResult] = []
                seen_urls = set()
                for match in re.finditer(r'data-tools=["\'](?P<data>\{.*?\})["\']', page_html, re.DOTALL):
                    payload = html.unescape(match.group("data"))
                    try:
                        item = json.loads(payload)
                    except json.JSONDecodeError:
                        continue

                    url = str(item.get("url") or item.get("link") or "").strip()
                    title = _clean_html_text(str(item.get("title") or ""))
                    if not url or not title or url in seen_urls:
                        continue

                    snippet_window = page_html[match.end(): match.end() + 450]
                    snippet = _clean_html_text(snippet_window)[:220] or title
                    seen_urls.add(url)
                    results.append(
                        SearchResult(
                            title=title[:120],
                            url=url,
                            snippet=snippet,
                            content=snippet,
                            source_type="baidu",
                            relevance_score=0.72,
                        )
                    )
                    if len(results) >= num_results:
                        break

                if results:
                    return results

                anchor_results = _extract_results_from_anchors(
                    page_html=page_html,
                    num_results=num_results,
                    source_type="baidu",
                    relevance_score=0.68,
                    blocked_domains=[
                        "fanyi.baidu.com",
                        "news.baidu.com",
                        "help.baidu.com",
                    ],
                )
                filtered = []
                for item in anchor_results:
                    lowered_url = item.url.lower()
                    if (
                        lowered_url in {"http://www.baidu.com/", "https://www.baidu.com/"}
                        or "www.baidu.com/gaoji/preferences" in lowered_url
                        or "www.baidu.com/cache/sethelp" in lowered_url
                        or "www.baidu.com/index.php" in lowered_url
                    ):
                        continue
                    filtered.append(item)
                return (filtered or anchor_results)[:num_results]

        except asyncio.TimeoutError:
            print(f"Baidu search timeout: timed out after {timeout_seconds}s")
            return []
        except aiohttp.ClientError as e:
            print(f"Baidu search error: {e}")
            return []
        except Exception as e:
            print(f"Baidu search unexpected error: {e}")
            return []


class SogouSearchTool(BaseSearchTool):
    """Sogou web search integration (free, no API key required)."""

    API_URL = "https://www.sogou.com/web"

    @async_retry(retries=2, delay=1.0, exceptions=(asyncio.TimeoutError, aiohttp.ClientError))
    async def search(self, query: str, num_results: int = 5) -> List[SearchResult]:
        """Perform Sogou search."""
        session = await self._get_session()
        timeout_seconds = int(float(os.getenv("SEARCH_TIMEOUT", "15")))
        params = {
            "query": query,
            "num": max(1, min(num_results, 20)),
            "ie": "utf8",
        }
        headers = {
            **DEFAULT_SEARCH_HEADERS,
            "Referer": "https://www.sogou.com/",
        }

        try:
            async with session.get(
                self.API_URL,
                params=params,
                headers=headers,
                allow_redirects=True,
                timeout=aiohttp.ClientTimeout(total=timeout_seconds),
            ) as response:
                response.raise_for_status()
                raw_html = await response.read()
                page_html = _decode_html_body(raw_html, response.charset)

                if (
                    "验证码用于确认这些请求" in page_html
                    or "SourceVerifyCode" in page_html
                    or "antispider" in page_html.lower()
                ):
                    print("Sogou search blocked by anti-bot verification.")
                    return []

                return _extract_results_from_anchors(
                    page_html=page_html,
                    num_results=num_results,
                    source_type="sogou",
                    relevance_score=0.66,
                    blocked_domains=[
                        "fankui.sogou.com",
                        "corp.sogou.com",
                        "fuwu.sogou.com",
                        "www.miibeian.gov.cn",
                    ],
                )

        except asyncio.TimeoutError:
            print(f"Sogou search timeout: timed out after {timeout_seconds}s")
            return []
        except aiohttp.ClientError as e:
            print(f"Sogou search error: {e}")
            return []
        except Exception as e:
            print(f"Sogou search unexpected error: {e}")
            return []


class SearchManager:
    """Manager for handling multiple search tools."""

    def __init__(self):
        self.tools: Dict[str, BaseSearchTool] = {}
        self._init_tools()

    def _init_tools(self):
        """Initialize available search tools."""
        baidu_enabled = os.getenv("BAIDU_ENABLED", "true").lower() == "true"
        sogou_enabled = os.getenv("SOGOU_ENABLED", "true").lower() == "true"
        duckduckgo_enabled = os.getenv("DUCKDUCKGO_ENABLED", "true").lower() == "true"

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

        # Try to initialize Baidu (no API key needed)
        if baidu_enabled:
            try:
                baidu = BaiduSearchTool()
                self.tools["baidu"] = baidu
                print("Baidu search tool initialized.")
            except Exception as e:
                print(f"Baidu search not available: {e}")
        else:
            print("Baidu search disabled via BAIDU_ENABLED=false.")

        # Try to initialize Sogou (no API key needed)
        if sogou_enabled:
            try:
                sogou = SogouSearchTool()
                self.tools["sogou"] = sogou
                print("Sogou search tool initialized.")
            except Exception as e:
                print(f"Sogou search not available: {e}")
        else:
            print("Sogou search disabled via SOGOU_ENABLED=false.")

        # Try to initialize DuckDuckGo (no API key needed)
        if duckduckgo_enabled:
            try:
                duckduckgo = DuckDuckGoSearchTool()
                self.tools["duckduckgo"] = duckduckgo
                print("DuckDuckGo search tool initialized.")
            except Exception as e:
                print(f"DuckDuckGo not available: {e}")
        else:
            print("DuckDuckGo search disabled via DUCKDUCKGO_ENABLED=false.")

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
            preferred_tool: Preferred search tool. If omitted, uses SEARCH_PREFERRED_TOOL (default: baidu).

        Returns:
            List of search results
        """
        if not self.tools:
            raise RuntimeError(
                "No search tools available. "
                "Please set TAVILY_API_KEY or SERPER_API_KEY, "
                "or enable Baidu/Sogou/DuckDuckGo (free, no API key required)."
            )

        configured_preferred = preferred_tool or os.getenv("SEARCH_PREFERRED_TOOL", "baidu")
        if configured_preferred:
            configured_preferred = configured_preferred.strip().lower()

        # Build fallback order:
        # 1) preferred tool (if available)
        # 2) default priority tools
        # 3) any remaining tools
        fallback_order: List[str] = []
        if configured_preferred in self.tools:
            fallback_order.append(configured_preferred)

        for name in ["baidu", "sogou", "tavily", "serper", "duckduckgo"]:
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

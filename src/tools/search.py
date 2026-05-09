"""Search tools for SwarmSearch."""

import os
import asyncio
import urllib.parse
import socket
import re
import html
import json
import logging
from functools import wraps
from typing import List, Optional, Dict, Any, Callable, TypeVar
from dataclasses import dataclass, field
from urllib.parse import urlparse
import aiohttp

T = TypeVar('T')
logger = logging.getLogger(__name__)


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
    """Async retry decorator for handling transient network errors."""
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
                        logger.error("Final attempt %d failed, giving up: %s", attempt + 1, e)
                        raise
                    logger.warning("Attempt %d failed: %s, retrying in %.1fs...", attempt + 1, e, current_delay)
                    await asyncio.sleep(current_delay)
                    current_delay *= backoff

            raise last_exception

        return wrapper
    return decorator


def _configure_aiohttp_session() -> aiohttp.ClientSession:
    """Create an aiohttp session with DNS configuration for Windows compatibility."""
    trust_env = os.getenv("AIOHTTP_TRUST_ENV", "true").lower() == "true"

    # Use threaded resolver on Windows to avoid async DNS issues
    resolver = None
    if os.name == 'nt':
        try:
            resolver = aiohttp.resolver.ThreadedResolver()
        except Exception:
            pass

    connector = None
    if os.name == 'nt':
        try:
            connector = aiohttp.TCPConnector(
                ttl_dns_cache=300,
                use_dns_cache=True,
                family=socket.AF_INET,
                limit=10,
                limit_per_host=5,
                force_close=False,
                enable_cleanup_closed=True,
                resolver=resolver
            )
        except Exception:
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
    # Remove all HTML tags (both closed and unclosed)
    text = re.sub(r"(?is)<[^>]*>", " ", text)
    # Remove unclosed tags that start with < but have no > in the remaining text
    text = re.sub(r"(?is)<[a-zA-Z/!][^\s>]*(?:\s[^>]*)?$", " ", text)
    # Remove残留的 attribute fragments like onmousedown="..."
    text = re.sub(r'(?:on\w+|data-\w+|class|id|style)\s*=\s*"[^"]*"', "", text)
    # Remove JavaScript-like fragments
    text = re.sub(r"(?i)return\s+\w+\s*\([^)]*\)", "", text)
    text = html.unescape(text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _is_likely_navigation_text(title: str) -> bool:
    normalized = title.strip().lower()
    if not normalized:
        return True

    blocked_tokens = (
        "返回首页", "意见反馈", "免责声明", "企业推广",
        "关于搜狗", "登录", "注册", "帮助",
        "setting", "feedback",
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
    # Always filter out Baidu cache redirects (no real content)
    blocked_domains.extend([
        "cache.baiducontent.com",
        "cache.baidu.com",
    ])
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
    crawled: bool = False
    crawl_success: bool = False
    crawl_method: Optional[str] = None  # "crawl4ai", "http_fallback", or None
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
        timeout_seconds = int(float(os.getenv("SEARCH_TIMEOUT", "15")))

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
            logger.error("Tavily search error: %s", e)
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
        timeout_seconds = int(float(os.getenv("SEARCH_TIMEOUT", "15")))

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
            logger.error("Serper search error: %s", e)
            return []


class DuckDuckGoSearchTool(BaseSearchTool):
    """DuckDuckGo search integration via HTML scraping."""

    API_URL = "https://html.duckduckgo.com/html/"

    def __init__(self, api_key: Optional[str] = None):
        super().__init__(api_key)

    @async_retry(retries=2, delay=1.0, exceptions=(asyncio.TimeoutError, aiohttp.ClientError))
    async def search(self, query: str, num_results: int = 5) -> List[SearchResult]:
        """Perform DuckDuckGo search using HTML scraping."""
        session = await self._get_session()
        timeout_seconds = int(float(os.getenv("SEARCH_TIMEOUT", "15")))

        headers = {
            **DEFAULT_SEARCH_HEADERS,
            "Content-Type": "application/x-www-form-urlencoded",
        }
        data = aiohttp.FormData()
        data.add_field("q", query)

        try:
            async with session.post(
                self.API_URL,
                data=data,
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=timeout_seconds, connect=5, sock_read=10),
                allow_redirects=True,
            ) as response:
                response.raise_for_status()
                raw_html = await response.read()
                page_html = _decode_html_body(raw_html, response.charset)

                # DuckDuckGo HTML results use <a class="result__a"> for titles
                # and <a class="result__snippet"> for snippets
                results: List[SearchResult] = []
                seen_urls = set()

                # First try: structured result blocks
                result_pattern = re.compile(
                    r'<a\b[^>]*class="result__a"[^>]*href=["\'](?P<url>[^"\']+)["\'][^>]*>(?P<title>.*?)</a>',
                    re.IGNORECASE | re.DOTALL,
                )
                snippet_pattern = re.compile(
                    r'<a\b[^>]*class="result__snippet"[^>]*>(?P<snippet>.*?)</a>',
                    re.IGNORECASE | re.DOTALL,
                )

                snippets = list(snippet_pattern.finditer(page_html))

                for i, match in enumerate(result_pattern.finditer(page_html)):
                    url = html.unescape(match.group("url")).strip()
                    if not url or url in seen_urls:
                        continue

                    # DuckDuckGo wraps URLs in a redirect; extract the actual URL
                    if "uddg=" in url:
                        parsed = urlparse(url)
                        uddg = urllib.parse.parse_qs(parsed.query).get("uddg", [""])[0]
                        if uddg:
                            url = html.unescape(uddg)

                    title = _clean_html_text(match.group("title"))
                    if len(title) < 3:
                        continue

                    # Get corresponding snippet
                    snippet = ""
                    if i < len(snippets):
                        snippet = _clean_html_text(snippets[i].group("snippet"))

                    if not snippet:
                        snippet = title

                    seen_urls.add(url)
                    results.append(SearchResult(
                        title=title[:120],
                        url=url,
                        snippet=snippet[:220],
                        content=snippet[:220],
                        source_type="web",
                        relevance_score=0.7,
                    ))

                    if len(results) >= num_results:
                        break

                # Fallback: generic anchor extraction
                if not results:
                    results = _extract_results_from_anchors(
                        page_html=page_html,
                        num_results=num_results,
                        source_type="duckduckgo",
                        relevance_score=0.65,
                        blocked_domains=["duckduckgo.com"],
                    )

                return results[:num_results]

        except asyncio.TimeoutError:
            logger.warning("DuckDuckGo search timeout after %ds", timeout_seconds)
            return []
        except aiohttp.ClientError as e:
            logger.error("DuckDuckGo search error: %s", e)
            return []
        except Exception as e:
            logger.error("DuckDuckGo search unexpected error: %s", e)
            return []


class BaiduSearchTool(BaseSearchTool):
    """Baidu web search integration (free, no API key required)."""

    API_URL = "https://www.baidu.com/s"

    def __init__(self, api_key: Optional[str] = None):
        super().__init__(api_key)
        self._langchain_wrapper = None
        self._init_langchain_wrapper()

    def _init_langchain_wrapper(self) -> None:
        """Try old langchain-community Baidu wrapper first."""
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
                logger.info("Baidu wrapper enabled via %s.%s.", module_name, class_name)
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
                    logger.warning("Baidu search blocked by anti-bot verification.")
                    return []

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
            logger.warning("Baidu search timeout after %ds", timeout_seconds)
            return []
        except aiohttp.ClientError as e:
            logger.error("Baidu search error: %s", e)
            return []
        except Exception as e:
            logger.error("Baidu search unexpected error: %s", e)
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
                    logger.warning("Sogou search blocked by anti-bot verification.")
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
            logger.warning("Sogou search timeout after %ds", timeout_seconds)
            return []
        except aiohttp.ClientError as e:
            logger.error("Sogou search error: %s", e)
            return []
        except Exception as e:
            logger.error("Sogou search unexpected error: %s", e)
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
            logger.info("Tavily search tool initialized.")
        except ValueError:
            logger.info("Tavily API key not found, skipping.")

        # Try to initialize Serper
        try:
            serper = SerperSearchTool()
            self.tools["serper"] = serper
            logger.info("Serper search tool initialized.")
        except ValueError:
            logger.info("Serper API key not found, skipping.")

        # Try to initialize Baidu (no API key needed)
        if baidu_enabled:
            try:
                baidu = BaiduSearchTool()
                self.tools["baidu"] = baidu
                logger.info("Baidu search tool initialized.")
            except Exception as e:
                logger.warning("Baidu search not available: %s", e)
        else:
            logger.info("Baidu search disabled.")

        # Try to initialize Sogou (no API key needed)
        if sogou_enabled:
            try:
                sogou = SogouSearchTool()
                self.tools["sogou"] = sogou
                logger.info("Sogou search tool initialized.")
            except Exception as e:
                logger.warning("Sogou search not available: %s", e)
        else:
            logger.info("Sogou search disabled.")

        # Try to initialize DuckDuckGo (no API key needed)
        if duckduckgo_enabled:
            try:
                duckduckgo = DuckDuckGoSearchTool()
                self.tools["duckduckgo"] = duckduckgo
                logger.info("DuckDuckGo search tool initialized.")
            except Exception as e:
                logger.warning("DuckDuckGo not available: %s", e)
        else:
            logger.info("DuckDuckGo search disabled.")

    async def search(
        self,
        query: str,
        num_results: int = 5,
        preferred_tool: Optional[str] = None
    ) -> List[SearchResult]:
        """Perform search using available tools with fallback."""
        if not self.tools:
            raise RuntimeError(
                "No search tools available. "
                "Please set TAVILY_API_KEY or SERPER_API_KEY, "
                "or enable Baidu/Sogou/DuckDuckGo (free, no API key required)."
            )

        configured_preferred = preferred_tool or os.getenv("SEARCH_PREFERRED_TOOL", "baidu")
        if configured_preferred:
            configured_preferred = configured_preferred.strip().lower()

        fallback_order: List[str] = []
        if configured_preferred in self.tools:
            fallback_order.append(configured_preferred)

        for name in ["baidu", "sogou", "tavily", "serper", "duckduckgo"]:
            if name in self.tools and name not in fallback_order:
                fallback_order.append(name)

        for name in self.tools.keys():
            if name not in fallback_order:
                fallback_order.append(name)

        for idx, tool_name in enumerate(fallback_order):
            tool = self.tools[tool_name]
            try:
                results = await tool.search(query, num_results)
            except Exception as e:
                logger.warning("Search tool '%s' raised error: %s", tool_name, e)
                results = []

            if results:
                if idx > 0:
                    logger.info("Search fallback succeeded with '%s'.", tool_name)
                return results

            if idx < len(fallback_order) - 1:
                logger.info("Search tool '%s' returned no results, trying next...", tool_name)

        return []

    async def search_all_parallel(
        self,
        query: str,
        num_results: int = 5,
        max_concurrency: int = 3
    ) -> Dict[str, List[SearchResult]]:
        """Search using all available tools in parallel."""
        semaphore = asyncio.Semaphore(max_concurrency)

        async def _search_one(name: str, tool: BaseSearchTool):
            async with semaphore:
                try:
                    return name, await tool.search(query, num_results)
                except Exception as e:
                    logger.warning("Parallel search '%s' failed: %s", name, e)
                    return name, []

        results = await asyncio.gather(
            *[_search_one(name, tool) for name, tool in self.tools.items()]
        )
        return dict(results)

    async def close(self):
        """Close all search tools."""
        for tool in self.tools.values():
            await tool.close()

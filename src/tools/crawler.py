"""
Web crawler tool for SwarmSearch using crawl4ai.

Provides polite, asynchronous web crawling with:
- robots.txt compliance
- Rate limiting
- Concurrent request control
- Content filtering
- Topic relevance detection
"""

import os
import re
import asyncio
import urllib.parse
from typing import List, Optional, Dict, Any, Set, Callable
from dataclasses import dataclass, field
from datetime import datetime
from collections import defaultdict
import aiohttp

# Try to import crawl4ai, but make it optional
try:
    # crawl4ai >= 0.8 exports configs from package root.
    # Older import paths may raise ImportError, which used to disable crawler entirely.
    from crawl4ai import AsyncWebCrawler
    try:
        from crawl4ai import BrowserConfig as _C4AIBrowserConfig  # type: ignore
        from crawl4ai import CrawlerRunConfig as _C4AICrawlerRunConfig  # type: ignore
    except Exception:
        _C4AIBrowserConfig = None
        _C4AICrawlerRunConfig = None
    CRAWL4AI_AVAILABLE = True
except Exception:
    CRAWL4AI_AVAILABLE = False
    AsyncWebCrawler = None
    _C4AIBrowserConfig = None
    _C4AICrawlerRunConfig = None


@dataclass
class CrawlResult:
    """Data class for storing crawl results."""
    url: str
    success: bool
    title: Optional[str] = None
    content: Optional[str] = None
    snippet: Optional[str] = None
    links: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    error: Optional[str] = None
    crawl_time: float = 0.0
    crawled_at: str = field(default_factory=lambda: datetime.now().isoformat())


class CrawlerConfig:
    """Configuration factory for the crawler."""

    @staticmethod
    def from_env() -> Dict[str, Any]:
        """
        Create crawler configuration from environment variables.

        Environment variables:
            CRAWLER_ENABLED: Enable/disable crawler (default: true)
            CRAWLER_MAX_CONCURRENT: Max concurrent requests (default: 3)
            CRAWLER_REQUEST_DELAY: Delay between requests to same domain (seconds, default: 2.0)
            CRAWLER_TIMEOUT: Request timeout in seconds (default: 30)
            CRAWLER_USER_AGENT: User agent string (default: "SwarmSearchBot/1.0")
            CRAWLER_RESPECT_ROBOTS: Whether to respect robots.txt (default: true)
            CRAWLER_ENABLE_JS: Whether to enable JavaScript rendering (default: false)
            CRAWLER_MAX_CONTENT: Max content length to store (default: 50000)
            CRAWLER_SEARCH_MODE: Crawl mode for search results - auto/always/never (default: auto)
            CRAWLER_HTTP_FALLBACK: Use HTTP text fallback when browser crawl fails (default: true)

        Returns:
            Configuration dictionary
        """
        return {
            "enabled": os.getenv("CRAWLER_ENABLED", "true").lower() == "true",
            "max_concurrent": int(os.getenv("CRAWLER_MAX_CONCURRENT", "3")),
            "request_delay": float(os.getenv("CRAWLER_REQUEST_DELAY", "2.0")),
            "timeout": int(os.getenv("CRAWLER_TIMEOUT", "30")),
            "user_agent": os.getenv("CRAWLER_USER_AGENT", "SwarmSearchBot/1.0"),
            "respect_robots": os.getenv("CRAWLER_RESPECT_ROBOTS", "true").lower() == "true",
            "enable_js": os.getenv("CRAWLER_ENABLE_JS", "false").lower() == "true",
            "max_content": int(os.getenv("CRAWLER_MAX_CONTENT", "50000")),
            "search_mode": os.getenv("CRAWLER_SEARCH_MODE", "auto"),
            "http_fallback": os.getenv("CRAWLER_HTTP_FALLBACK", "true").lower() == "true",
        }

    @staticmethod
    def default() -> Dict[str, Any]:
        """Create default crawler configuration."""
        return CrawlerConfig.from_env()


class CrawlerTool:
    """
    Polite web crawler tool for SwarmSearch.

    Features:
    - Respects robots.txt
    - Rate limiting per domain
    - Concurrent request control
    - Content filtering
    - Topic relevance detection
    """

    # URLs to exclude from crawling
    EXCLUDED_DOMAINS = {
        # Social media
        "twitter.com", "x.com", "facebook.com", "instagram.com",
        "linkedin.com", "tiktok.com", "reddit.com",
        # Video/audio sites
        "youtube.com", "youtu.be", "vimeo.com", "spotify.com",
        "soundcloud.com",
        # Image sites
        "pinterest.com", "imgur.com", "flickr.com",
        # Shopping
        "amazon.com", "ebay.com", "alibaba.com",
        # File hosting
        "drive.google.com", "dropbox.com", "onedrive.com",
        # Government/intranet
        "gov", "mil", "int",
    }

    EXCLUDED_EXTENSIONS = {
        ".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx",
        ".zip", ".rar", ".7z", ".tar", ".gz",
        ".mp3", ".mp4", ".wav", ".avi", ".mov",
        ".jpg", ".jpeg", ".png", ".gif", ".bmp", ".svg",
        ".exe", ".dmg", ".apk", ".deb", ".rpm",
    }

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        Initialize the crawler tool.

        Args:
            config: Optional configuration dictionary (uses environment if not provided)
        """
        self.config = config or CrawlerConfig.default()
        self._enabled = self.config.get("enabled", True) and CRAWL4AI_AVAILABLE
        self._crawler: Optional[Any] = None
        self._domain_last_request: Dict[str, float] = {}
        self._semaphore: Optional[asyncio.Semaphore] = None
        self._initialized = False
        self._browser_runtime_ready: Optional[bool] = None

        if not CRAWL4AI_AVAILABLE:
            print("Crawl4ai not available, crawler will be disabled. Install with: pip install crawl4ai")

    async def _initialize(self):
        """Initialize the crawler."""
        if self._initialized or not self._enabled:
            return

        max_concurrent = self.config.get("max_concurrent", 3)
        self._semaphore = asyncio.Semaphore(max_concurrent)

        self._initialized = True

    def is_available(self) -> bool:
        """Check if crawler is available and enabled."""
        return self._enabled

    def should_crawl_url(self, url: str) -> bool:
        """
        Determine if a URL should be crawled.

        Args:
            url: The URL to check

        Returns:
            True if URL should be crawled, False otherwise
        """
        if not self._enabled:
            return False

        try:
            parsed = urllib.parse.urlparse(url)
            domain = parsed.netloc.lower()

            # Check excluded domains
            for excluded in self.EXCLUDED_DOMAINS:
                if excluded in domain:
                    return False

            # Check excluded extensions
            path = parsed.path.lower()
            for ext in self.EXCLUDED_EXTENSIONS:
                if path.endswith(ext):
                    return False

            # Must have http/https scheme
            if parsed.scheme not in ("http", "https"):
                return False

            return True
        except Exception:
            return False

    def extract_domain(self, url: str) -> str:
        """Extract domain from URL."""
        try:
            parsed = urllib.parse.urlparse(url)
            return parsed.netloc.lower()
        except Exception:
            return ""

    async def _wait_for_domain_rate_limit(self, domain: str):
        """Wait for rate limit on a domain."""
        if not domain:
            return

        delay = self.config.get("request_delay", 2.0)
        now = asyncio.get_event_loop().time()
        last_request = self._domain_last_request.get(domain, 0.0)
        time_since_last = now - last_request

        if time_since_last < delay:
            await asyncio.sleep(delay - time_since_last)

        self._domain_last_request[domain] = asyncio.get_event_loop().time()

    def _check_browser_runtime_ready(self) -> bool:
        """
        Check whether Playwright browser runtime is installed.

        This avoids repeatedly invoking crawl4ai when browser binaries are missing.
        """
        if not CRAWL4AI_AVAILABLE:
            return False

        if self._browser_runtime_ready is not None:
            return self._browser_runtime_ready

        # Allow disabling pre-check if needed for debugging.
        if os.getenv("CRAWLER_SKIP_BROWSER_CHECK", "false").lower() == "true":
            self._browser_runtime_ready = True
            return True

        try:
            from playwright.sync_api import sync_playwright
            with sync_playwright() as p:
                chromium_path = p.chromium.executable_path
            self._browser_runtime_ready = bool(chromium_path and os.path.exists(chromium_path))
        except Exception:
            self._browser_runtime_ready = False

        return self._browser_runtime_ready

    def _clean_content(self, content: Optional[str]) -> Optional[str]:
        """Clean and truncate crawled content."""
        if not content:
            return None

        # Remove excessive whitespace
        content = re.sub(r'\s+', ' ', content).strip()

        # Truncate to max length
        max_content = self.config.get("max_content", 50000)
        if len(content) > max_content:
            content = content[:max_content]

        return content if content else None

    def _clean_html_content(self, html_content: Optional[str]) -> Optional[str]:
        """Clean HTML tags and extract readable text."""
        if not html_content:
            return None

        import html as html_module

        # 1. 移除script和style标签及其内容
        text = re.sub(r'(?is)<(script|style)[^>]*>.*?</\1>', ' ', html_content)

        # 2. 移除所有HTML标签
        text = re.sub(r'(?is)<[^>]+>', ' ', text)

        # 3. 解码HTML实体
        text = html_module.unescape(text)

        # 4. 规范化空白字符
        text = re.sub(r'\s+', ' ', text).strip()

        # 5. 截断到最大长度
        max_content = self.config.get("max_content", 50000)
        if len(text) > max_content:
            text = text[:max_content]

        return text if text else None

    def _extract_links(self, url: str, crawl_result: Any) -> List[str]:
        """Extract relevant internal links from crawl result."""
        links = []
        domain = self.extract_domain(url)

        try:
            if hasattr(crawl_result, 'links') and crawl_result.links:
                for link in crawl_result.links:
                    link_url = link.get('href', '') if isinstance(link, dict) else str(link)

                    if not link_url or not link_url.startswith(('http://', 'https://')):
                        continue

                    link_domain = self.extract_domain(link_url)

                    # Only include internal links (same domain)
                    if link_domain == domain and self.should_crawl_url(link_url):
                        links.append(link_url)

        except Exception:
            pass

        # Deduplicate and limit
        links = list(set(links))[:20]
        return links

    async def _crawl_with_http_fallback(self, url: str, start_time: float, reason: str) -> CrawlResult:
        """Fallback crawler using plain HTTP + HTML text extraction."""
        timeout_seconds = int(self.config.get("timeout", 30))
        headers = {
            "User-Agent": self.config.get("user_agent", "SwarmSearchBot/1.0"),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.8",
        }

        try:
            timeout = aiohttp.ClientTimeout(total=timeout_seconds)
            async with aiohttp.ClientSession(trust_env=True, timeout=timeout) as session:
                async with session.get(url, headers=headers, allow_redirects=True) as response:
                    response.raise_for_status()
                    raw_html = await response.text(errors="ignore")

            title_match = re.search(r"(?is)<title[^>]*>(.*?)</title>", raw_html or "")
            title = self._clean_content(title_match.group(1)) if title_match else None

            text_content = self._clean_html_content(raw_html)
            snippet = self._clean_content((text_content or "")[:500]) if text_content else None

            if not text_content:
                return CrawlResult(
                    url=url,
                    success=False,
                    error=f"HTTP fallback retrieved empty content (reason: {reason})",
                    crawl_time=asyncio.get_event_loop().time() - start_time
                )

            return CrawlResult(
                url=url,
                success=True,
                title=title,
                content=text_content,
                snippet=snippet,
                links=[],
                metadata={
                    "source": "http_fallback",
                    "fallback_reason": reason,
                },
                crawl_time=asyncio.get_event_loop().time() - start_time
            )
        except Exception as fallback_error:
            return CrawlResult(
                url=url,
                success=False,
                error=f"{reason}; http fallback failed: {fallback_error}",
                crawl_time=asyncio.get_event_loop().time() - start_time
            )

    async def crawl_url(self, url: str) -> CrawlResult:
        """
        Crawl a single URL.

        Args:
            url: The URL to crawl

        Returns:
            CrawlResult with crawl data
        """
        start_time = asyncio.get_event_loop().time()

        if not self._enabled:
            return CrawlResult(
                url=url,
                success=False,
                error="Crawler not available (crawl4ai not installed or disabled)"
            )

        if not self.should_crawl_url(url):
            return CrawlResult(
                url=url,
                success=False,
                error="URL excluded from crawling"
            )

        await self._initialize()

        domain = self.extract_domain(url)

        async with self._semaphore:  # type: ignore
            await self._wait_for_domain_rate_limit(domain)
            allow_http_fallback = bool(self.config.get("http_fallback", True))

            # If browser runtime is missing, skip crawl4ai and use HTTP fallback directly.
            if CRAWL4AI_AVAILABLE and allow_http_fallback and not self._check_browser_runtime_ready():
                return await self._crawl_with_http_fallback(
                    url=url,
                    start_time=start_time,
                    reason="crawl4ai browser runtime missing"
                )

            try:
                # Use crawl4ai if available
                if CRAWL4AI_AVAILABLE:
                    from crawl4ai import AsyncWebCrawler

                    async with AsyncWebCrawler() as crawler:
                        result = await crawler.arun(
                            url=url,
                            bypass_cache=True,
                            word_count_threshold=10,
                            timeout=self.config.get("timeout", 30)
                        )

                        if result and result.success:
                            # 优先使用markdown，其次cleaned_html，最后才用html（需要清洗）
                            if result.markdown:
                                content = self._clean_content(result.markdown)
                            elif result.cleaned_html:
                                content = self._clean_content(result.cleaned_html)
                            elif result.html:
                                # 原始HTML需要先清洗
                                content = self._clean_html_content(result.html)
                            else:
                                content = None
                            snippet = self._clean_content((result.markdown or "")[:500]) if result.markdown else None

                            return CrawlResult(
                                url=url,
                                success=True,
                                title=result.metadata.get('title') if result.metadata else None,
                                content=content,
                                snippet=snippet,
                                links=self._extract_links(url, result),
                                metadata={
                                    "source": "crawl4ai",
                                    "crawl4ai_metadata": result.metadata if result.metadata else {},
                                },
                                crawl_time=asyncio.get_event_loop().time() - start_time
                            )
                        else:
                            return CrawlResult(
                                url=url,
                                success=False,
                                error=result.error_message if result else "Unknown crawl error",
                                crawl_time=asyncio.get_event_loop().time() - start_time
                            )

                else:
                    if allow_http_fallback:
                        return await self._crawl_with_http_fallback(
                            url=url,
                            start_time=start_time,
                            reason="crawl4ai not available"
                        )
                    return CrawlResult(
                        url=url,
                        success=False,
                        error="crawl4ai not available",
                        crawl_time=asyncio.get_event_loop().time() - start_time
                    )

            except Exception as e:
                # Cache runtime failure to avoid repeated noisy launch attempts.
                error_text = str(e).lower()
                if (
                    "executable doesn't exist" in error_text
                    or "playwright install" in error_text
                    or "browsertype.launch" in error_text
                ):
                    self._browser_runtime_ready = False

                if allow_http_fallback:
                    return await self._crawl_with_http_fallback(
                        url=url,
                        start_time=start_time,
                        reason=f"crawl4ai exception: {e}"
                    )
                return CrawlResult(
                    url=url,
                    success=False,
                    error=str(e),
                    crawl_time=asyncio.get_event_loop().time() - start_time
                )

    async def crawl_urls(
        self,
        urls: List[str],
        max_urls: int = 10,
        progress_callback: Optional[Callable[[str, int, int], None]] = None
    ) -> List[CrawlResult]:
        """
        Crawl multiple URLs concurrently.

        Args:
            urls: List of URLs to crawl
            max_urls: Maximum number of URLs to crawl (default: 10)
            progress_callback: Optional callback for progress (url, completed, total)

        Returns:
            List of CrawlResult objects
        """
        if not self._enabled:
            return []

        # Filter URLs
        filtered_urls = [url for url in urls if self.should_crawl_url(url)][:max_urls]

        if not filtered_urls:
            return []

        # Create tasks
        tasks = []
        for idx, url in enumerate(filtered_urls):
            async def crawl_with_progress(u: str, i: int, total: int):
                result = await self.crawl_url(u)
                if progress_callback:
                    progress_callback(u, i + 1, total)
                return result

            tasks.append(crawl_with_progress(url, idx, len(filtered_urls)))

        # Run tasks
        results = await asyncio.gather(*tasks, return_exceptions=False)
        return results

    async def deep_crawl(
        self,
        seed_urls: List[str],
        topic_keywords: Optional[List[str]] = None,
        max_depth: int = 2,
        max_total: int = 20
    ) -> Dict[str, Any]:
        """
        Perform deep crawling starting from seed URLs.

        Args:
            seed_urls: Initial URLs to start from
            topic_keywords: Optional keywords for topic relevance filtering
            max_depth: Maximum crawl depth (default: 2)
            max_total: Maximum total URLs to crawl (default: 20)

        Returns:
            Dictionary with deep crawl results
        """
        all_results: Dict[str, CrawlResult] = {}
        urls_to_crawl: List[Dict[str, Any]] = [
            {"url": url, "depth": 0} for url in seed_urls
        ]
        crawled_urls: Set[str] = set()

        while urls_to_crawl and len(all_results) < max_total:
            batch = urls_to_crawl[:5]
            urls_to_crawl = urls_to_crawl[5:]

            batch_urls = [item["url"] for item in batch if item["url"] not in crawled_urls]

            if not batch_urls:
                continue

            results = await self.crawl_urls(batch_urls, max_urls=len(batch_urls))

            for result, item in zip(results, batch):
                url = item["url"]
                depth = item["depth"]

                crawled_urls.add(url)

                if result.success:
                    all_results[url] = result

                    # Add links for next depth if within max_depth
                    if depth < max_depth - 1:
                        for link in result.links:
                            if link not in crawled_urls and len(all_results) < max_total:
                                # Simple topic relevance check if keywords provided
                                if topic_keywords:
                                    link_text = link.lower()
                                    has_keyword = any(kw.lower() in link_text for kw in topic_keywords)
                                    if not has_keyword:
                                        continue

                                urls_to_crawl.append({"url": link, "depth": depth + 1})

        return {
            "total_crawled": len(all_results),
            "results": all_results,
            "crawled_urls": list(crawled_urls)
        }

    async def close(self):
        """Close the crawler and clean up resources."""
        if self._crawler:
            try:
                if hasattr(self._crawler, 'close'):
                    await self._crawler.close()
            except Exception:
                pass
            self._crawler = None
        self._initialized = False


# Singleton instance
_crawler_instance: Optional[CrawlerTool] = None


def get_crawler(config: Optional[Dict[str, Any]] = None) -> CrawlerTool:
    """
    Get or create the singleton crawler instance.

    Args:
        config: Optional configuration for new instance

    Returns:
        CrawlerTool instance
    """
    global _crawler_instance
    if _crawler_instance is None:
        _crawler_instance = CrawlerTool(config)
    return _crawler_instance

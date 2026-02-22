"""Configuration settings for SwarmSearch."""

import os
import json
from dataclasses import dataclass
from typing import Optional, Dict, Any


def load_keys_json() -> Dict[str, Any]:
    """Load keys.json configuration file."""
    # 搜索 keys.json 的路径
    keys_paths = [
        # 当前工作目录
        os.path.join(os.getcwd(), "keys.json"),
        # 父目录 (项目根目录)
        os.path.join(os.path.dirname(os.path.dirname(__file__)), "keys.json"),
        # 上级目录
        os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "keys.json"),
        # 用户主目录
        os.path.join(os.path.expanduser("~"), "keys.json"),
    ]

    for path in keys_paths:
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    print(f"[OK] Loaded config: {path}")
                    return data
            except Exception as e:
                print(f"[ERROR] Failed to load {path}: {e}")
                continue

    print("[WARNING] keys.json config file not found")
    return {}


# 全局加载 keys.json
KEYS_CONFIG = load_keys_json()


@dataclass
class SearchConfig:
    """Search API configuration."""
    tavily_api_key: Optional[str] = None
    serper_api_key: Optional[str] = None
    baidu_enabled: bool = True
    sogou_enabled: bool = True
    duckduckgo_enabled: bool = True
    max_search_results: int = 5
    search_timeout: int = 30


@dataclass
class LLMConfig:
    """LLM API configuration."""
    provider: str = "alibaba"
    model: str = "qwen-flash"
    api_key: Optional[str] = None
    base_url: Optional[str] = None
    temperature: float = 0.7
    max_tokens: int = 4096


@dataclass
class CrawlerConfig:
    """Web crawler configuration."""
    timeout: int = 30
    max_retries: int = 3
    respect_robots_txt: bool = True
    user_agent: str = "SwarmSearch/1.0 (Research Bot)"
    polite_delay: float = 1.0


@dataclass
class VectorStoreConfig:
    """Vector store configuration."""
    db_path: str = "./vector_db"
    collection_name: str = "research_records"
    embedding_model: str = "text-embedding-3-small"
    embedding_dimensions: int = 1536
    similarity_threshold: float = 0.7
    max_results: int = 5


def get_search_config() -> SearchConfig:
    """Get search configuration from environment or keys.json."""
    # First try keys.json
    if KEYS_CONFIG:
        search_config = KEYS_CONFIG.get("search", {})
        if search_config:
            return SearchConfig(
                tavily_api_key=search_config.get("tavily_api_key"),
                serper_api_key=search_config.get("serper_api_key"),
                baidu_enabled=search_config.get("baidu_enabled", True),
                sogou_enabled=search_config.get("sogou_enabled", True),
                duckduckgo_enabled=search_config.get("duckduckgo_enabled", True),
                max_search_results=search_config.get("max_search_results", 5),
                search_timeout=search_config.get("search_timeout", 30),
            )

    # Fall back to environment variables
    return SearchConfig(
        tavily_api_key=os.getenv("TAVILY_API_KEY"),
        serper_api_key=os.getenv("SERPER_API_KEY"),
        baidu_enabled=os.getenv("BAIDU_ENABLED", "true").lower() == "true",
        sogou_enabled=os.getenv("SOGOU_ENABLED", "true").lower() == "true",
        duckduckgo_enabled=os.getenv("DUCKDUCKGO_ENABLED", "true").lower() == "true",
        max_search_results=int(os.getenv("MAX_SEARCH_RESULTS", "5")),
        search_timeout=int(os.getenv("SEARCH_TIMEOUT", "30")),
    )


def get_llm_config() -> LLMConfig:
    """Get LLM configuration from environment or keys.json."""
    # First try keys.json
    if KEYS_CONFIG:
        llm_config = KEYS_CONFIG.get("llm", {})
        if llm_config:
            return LLMConfig(
                provider=llm_config.get("provider", "alibaba"),
                model=llm_config.get("model", "qwen-flash"),
                api_key=llm_config.get("api_key"),
                base_url=llm_config.get("base_url"),
                temperature=llm_config.get("temperature", 0.7),
                max_tokens=llm_config.get("max_tokens", 4096),
            )

    # Fall back to environment variables
    return LLMConfig(
        provider=os.getenv("LLM_PROVIDER", "alibaba"),
        model=os.getenv("LLM_MODEL", "qwen-flash"),
        api_key=os.getenv("LLM_API_KEY"),
        base_url=os.getenv("LLM_BASE_URL"),
        temperature=float(os.getenv("LLM_TEMPERATURE", "0.7")),
        max_tokens=int(os.getenv("LLM_MAX_TOKENS", "4096")),
    )


def get_crawler_config() -> CrawlerConfig:
    """Get crawler configuration."""
    return CrawlerConfig(
        timeout=int(os.getenv("CRAWLER_TIMEOUT", "30")),
        max_retries=int(os.getenv("CRAWLER_MAX_RETRIES", "3")),
        respect_robots_txt=os.getenv("RESPECT_ROBOTS_TXT", "true").lower() == "true",
        user_agent=os.getenv("CRAWLER_USER_AGENT", "SwarmSearch/1.0 (Research Bot)"),
        polite_delay=float(os.getenv("CRAWLER_POLITE_DELAY", "1.0")),
    )


def get_vector_store_config() -> VectorStoreConfig:
    """Get vector store configuration."""
    return VectorStoreConfig(
        db_path=os.getenv("VECTOR_DB_PATH", "./vector_db"),
        collection_name=os.getenv("VECTOR_COLLECTION_NAME", "research_records"),
        embedding_model=os.getenv("EMBEDDING_MODEL", "text-embedding-3-small"),
        embedding_dimensions=int(os.getenv("EMBEDDING_DIMENSIONS", "1536")),
        similarity_threshold=float(os.getenv("SIMILARITY_THRESHOLD", "0.7")),
        max_results=int(os.getenv("VECTOR_MAX_RESULTS", "5")),
    )

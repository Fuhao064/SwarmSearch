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
                    print(f"✓ 加载配置: {path}")
                    return data
            except Exception as e:
                print(f"✗ 无法加载 {path}: {e}")
                continue

    print("⚠ 未找到 keys.json 配置文件")
    return {}


# 全局加载 keys.json
KEYS_CONFIG = load_keys_json()


@dataclass
class SearchConfig:
    """Search API configuration."""
    tavily_api_key: Optional[str] = None
    serper_api_key: Optional[str] = None
    duckduckgo_enabled: bool = True
    max_search_results: int = 5
    search_timeout: int = 30

    def __post_init__(self):
        if self.tavily_api_key is None:
            self.tavily_api_key = os.getenv("TAVILY_API_KEY")
        if self.serper_api_key is None:
            self.serper_api_key = os.getenv("SERPER_API_KEY")
        # Check if DuckDuckGo is disabled via env var
        duckduckgo_disabled = os.getenv("DUCKDUCKGO_DISABLED", "").lower() in ("true", "1", "yes")
        self.duckduckgo_enabled = not duckduckgo_disabled


@dataclass
class LLMConfig:
    """LLM configuration."""
    model_name: str = "gpt-4o-mini"
    temperature: float = 0.7
    max_tokens: int = 4096
    api_key: Optional[str] = None
    base_url: Optional[str] = None

    def __post_init__(self):
        # 首先检查环境变量
        env_model = os.getenv("LLM_MODEL")
        env_api_key = os.getenv("OPENAI_API_KEY")
        env_base_url = os.getenv("OPENAI_API_BASE")

        if env_model:
            self.model_name = env_model
        if env_api_key:
            self.api_key = env_api_key
        if env_base_url:
            self.base_url = env_base_url

        # 然后从 keys.json 加载（如果环境变量未设置）
        if KEYS_CONFIG:
            # 尝试从 keys.json 获取模型配置
            # 优先级：1. 当前设置的 model_name 2. 第一个可用的模型
            target_model = self.model_name

            # 如果 model_name 在 keys.json 中，使用它的配置
            if target_model in KEYS_CONFIG:
                model_config = KEYS_CONFIG[target_model]
                if not self.api_key:
                    self.api_key = model_config.get("api_key")
                if not self.base_url:
                    self.base_url = model_config.get("base_url")
                self.model_name = model_config.get("model_name", target_model)
            else:
                # 尝试使用 keys.json 中的第一个模型配置
                for model_name, model_config in KEYS_CONFIG.items():
                    if isinstance(model_config, dict) and "api_key" in model_config:
                        if not self.api_key:
                            self.api_key = model_config.get("api_key")
                        if not self.base_url:
                            self.base_url = model_config.get("base_url")
                        self.model_name = model_config.get("model_name", model_name)
                        break

    @classmethod
    def from_model_name(cls, model_name: str) -> "LLMConfig":
        """从 keys.json 中指定模型名称创建配置。"""
        config = cls()
        config.model_name = model_name

        if KEYS_CONFIG and model_name in KEYS_CONFIG:
            model_config = KEYS_CONFIG[model_name]
            config.api_key = model_config.get("api_key")
            config.base_url = model_config.get("base_url")
            config.model_name = model_config.get("model_name", model_name)

        return config


@dataclass
class ResearchConfig:
    """Research workflow configuration."""
    max_iterations: int = 5
    max_subqueries: int = 3
    min_confidence_score: float = 0.7
    enable_recursion: bool = True
    max_depth: int = 2


@dataclass
class VectorStoreConfig:
    """Vector store configuration."""
    # ChromaDB 配置
    persist_directory: str = "./data/vector_store"
    collection_name: str = "swarmsearch_research"

    # 嵌入配置
    embedding_provider: str = "local"  # "local" 或 "llm"
    local_embedding_model: str = "all-MiniLM-L6-v2"

    # 搜索配置
    default_top_k: int = 5
    similarity_threshold: float = 0.7

    def __post_init__(self):
        # 从环境变量加载配置
        persist_dir = os.getenv("VECTOR_STORE_DIR")
        if persist_dir:
            self.persist_directory = persist_dir

        provider = os.getenv("EMBEDDING_PROVIDER")
        if provider:
            self.embedding_provider = provider

        model = os.getenv("LOCAL_EMBEDDING_MODEL")
        if model:
            self.local_embedding_model = model


@dataclass
class AppConfig:
    """Application configuration."""
    search: SearchConfig
    llm: LLMConfig
    research: ResearchConfig
    vector_store: VectorStoreConfig

    @classmethod
    def from_env(cls) -> "AppConfig":
        """Create configuration from environment variables."""
        return cls(
            search=SearchConfig(),
            llm=LLMConfig(),
            research=ResearchConfig(),
            vector_store=VectorStoreConfig()
        )

    @classmethod
    def with_model(cls, model_name: str) -> "AppConfig":
        """使用指定的模型创建配置。"""
        return cls(
            search=SearchConfig(),
            llm=LLMConfig.from_model_name(model_name),
            research=ResearchConfig(),
            vector_store=VectorStoreConfig()
        )

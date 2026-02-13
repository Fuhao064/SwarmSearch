"""Utility helpers for SwarmSearch."""

import asyncio
from typing import Any, Callable, List, TypeVar
from functools import wraps
import time
import json
from pathlib import Path

T = TypeVar('T')


def load_llm_config(provider: str = "alibaba", model_key: str = "qwen-flash") -> dict:
    """Load LLM configuration from keys.json."""
    keys_path = Path("keys.json")
    if not keys_path.exists():
        # Try to find it in the root if we are in src/utils
        keys_path = Path(__file__).parents[2] / "keys.json"

    if not keys_path.exists():
        return {}

    try:
        with open(keys_path, "r", encoding="utf-8") as f:
            config = json.load(f)
            provider_config = config.get("providers", {}).get(provider, {})
            if provider_config:
                model_name = provider_config.get("models", {}).get(model_key, model_key)
                return {
                    "base_url": provider_config.get("base_url"),
                    "api_key": provider_config.get("api_key"),
                    "model_name": model_name
                }
    except Exception as e:
        print(f"Error loading keys.json: {e}")
    
    return {}


def retry_on_error(
    max_retries: int = 3,
    delay: float = 1.0,
    exceptions: tuple = (Exception,)
):
    """Decorator to retry a function on error."""
    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @wraps(func)
        async def async_wrapper(*args, **kwargs) -> T:
            last_exception = None
            for attempt in range(max_retries):
                try:
                    return await func(*args, **kwargs)
                except exceptions as e:
                    last_exception = e
                    if attempt < max_retries - 1:
                        wait_time = delay * (2 ** attempt)  # Exponential backoff
                        print(f"Attempt {attempt + 1} failed: {e}. Retrying in {wait_time:.1f}s...")
                        await asyncio.sleep(wait_time)
            raise last_exception

        @wraps(func)
        def sync_wrapper(*args, **kwargs) -> T:
            last_exception = None
            for attempt in range(max_retries):
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    last_exception = e
                    if attempt < max_retries - 1:
                        wait_time = delay * (2 ** attempt)
                        print(f"Attempt {attempt + 1} failed: {e}. Retrying in {wait_time:.1f}s...")
                        time.sleep(wait_time)
            raise last_exception

        return async_wrapper if asyncio.iscoroutinefunction(func) else sync_wrapper
    return decorator


def truncate_text(text: str, max_length: int = 1000, suffix: str = "...") -> str:
    """Truncate text to maximum length."""
    if len(text) <= max_length:
        return text
    return text[:max_length - len(suffix)] + suffix


def format_duration(seconds: float) -> str:
    """Format duration in seconds to human readable string."""
    if seconds < 60:
        return f"{seconds:.1f}s"
    elif seconds < 3600:
        minutes = seconds / 60
        return f"{minutes:.1f}m"
    else:
        hours = seconds / 3600
        return f"{hours:.1f}h"


async def gather_with_concurrency(
    tasks: List[asyncio.Task],
    max_concurrency: int = 5
) -> List[Any]:
    """Gather tasks with limited concurrency."""
    semaphore = asyncio.Semaphore(max_concurrency)

    async def sem_task(task):
        async with semaphore:
            return await task

    return await asyncio.gather(*[sem_task(t) for t in tasks])


def merge_dicts(base: dict, override: dict) -> dict:
    """Deep merge two dictionaries."""
    result = base.copy()
    for key, value in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = merge_dicts(result[key], value)
        else:
            result[key] = value
    return result


class Timer:
    """Context manager for timing code blocks."""

    def __init__(self, name: str = "Operation"):
        self.name = name
        self.start_time = None
        self.elapsed = None

    def __enter__(self):
        self.start_time = time.time()
        return self

    def __exit__(self, *args):
        self.elapsed = time.time() - self.start_time
        print(f"{self.name} completed in {format_duration(self.elapsed)}")

    def __str__(self):
        if self.elapsed is None:
            return f"{self.name}: in progress..."
        return f"{self.name}: {format_duration(self.elapsed)}"

"""Utility helpers for SwarmSearch."""

import asyncio
import inspect
from typing import Any, Callable, List, TypeVar
from functools import wraps
import time

from .env_loader import load_keys_json

T = TypeVar('T')


def load_llm_config(provider: str = "alibaba", model_key: str = "qwen-flash") -> dict:
    """Load LLM configuration from keys.json."""
    config = load_keys_json()
    provider_config = config.get("providers", {}).get(provider, {}) if isinstance(config, dict) else {}
    if isinstance(provider_config, dict):
        model_name = provider_config.get("models", {}).get(model_key, model_key)
        return {
            "base_url": provider_config.get("base_url"),
            "api_key": provider_config.get("api_key"),
            "model_name": model_name,
        }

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
    coros: List[Any],
    max_concurrency: int = 5
) -> List[Any]:
    """Gather coroutines (or awaitables) with limited concurrency."""
    semaphore = asyncio.Semaphore(max_concurrency)

    async def sem_task(coro):
        async with semaphore:
            return await coro

    return await asyncio.gather(*[sem_task(c) for c in coros])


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


def invoke_progress_callback(
    progress_callback: Callable[[dict], Any],
    progress_payload: dict,
) -> None:
    """
    Invoke progress callback safely for both sync and async callbacks.
    """
    if not callable(progress_callback):
        return

    try:
        maybe_awaitable = progress_callback(progress_payload)
        if inspect.isawaitable(maybe_awaitable):
            try:
                asyncio.get_running_loop().create_task(maybe_awaitable)
            except RuntimeError:
                # Fallback when no running event loop is available.
                asyncio.run(maybe_awaitable)
    except Exception:
        pass

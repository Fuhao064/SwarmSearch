"""Environment bootstrap helpers for .env + keys.json integration."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from dotenv import load_dotenv


def _unique_paths(paths: List[Path]) -> List[Path]:
    seen = set()
    ordered: List[Path] = []
    for path in paths:
        resolved = path.resolve()
        if resolved not in seen:
            seen.add(resolved)
            ordered.append(resolved)
    return ordered


def _candidate_paths(filename: str) -> List[Path]:
    this_file = Path(__file__).resolve()
    project_root = this_file.parents[2]
    return _unique_paths(
        [
            Path.cwd() / filename,
            project_root / filename,
            this_file.parent / filename,
            Path.home() / filename,
        ]
    )


def find_config_file(filename: str) -> Optional[Path]:
    """Locate a config file in common project/user locations."""
    for path in _candidate_paths(filename):
        if path.exists() and path.is_file():
            return path
    return None


def load_keys_json() -> Dict[str, Any]:
    """Load keys.json from common locations."""
    keys_path = find_config_file("keys.json")
    if not keys_path:
        return {}

    try:
        with open(keys_path, "r", encoding="utf-8") as file:
            data = json.load(file)
            return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def resolve_provider_model(
    keys: Dict[str, Any],
    preferred_provider: Optional[str] = None,
    preferred_model: Optional[str] = None,
) -> Tuple[str, str]:
    """Resolve provider/model from args -> env -> keys defaults."""
    providers = keys.get("providers", {}) if isinstance(keys, dict) else {}
    if not isinstance(providers, dict):
        providers = {}

    provider = preferred_provider or os.getenv("LLM_PROVIDER")
    if not provider:
        provider = next(iter(providers.keys()), "alibaba")

    provider_models = providers.get(provider, {}).get("models", {})
    if not isinstance(provider_models, dict):
        provider_models = {}

    model_key = preferred_model or os.getenv("LLM_MODEL_KEY")
    if not model_key:
        model_key = next(iter(provider_models.keys()), "qwen-flash")

    return provider, model_key


def _is_placeholder_env(value: Optional[str]) -> bool:
    if value is None:
        return True
    normalized = value.strip().lower()
    if not normalized:
        return True
    markers = (
        "your_",
        "changeme",
        "placeholder",
        "_here",
        "<your",
        "example",
    )
    return any(marker in normalized for marker in markers)


def _set_env(name: str, value: Optional[str], overwrite: bool) -> None:
    if not value:
        return
    current = os.getenv(name)
    if overwrite or _is_placeholder_env(current):
        os.environ[name] = value


def _set_bool_env(name: str, value: Any, overwrite: bool) -> None:
    if value is None:
        return
    if isinstance(value, bool):
        bool_value = value
    else:
        normalized = str(value).strip().lower()
        if normalized not in {"true", "false", "1", "0", "yes", "no", "on", "off"}:
            return
        bool_value = normalized in {"true", "1", "yes", "on"}
    _set_env(name, "true" if bool_value else "false", overwrite)


def apply_keys_to_env(
    keys: Dict[str, Any],
    provider: Optional[str] = None,
    model_key: Optional[str] = None,
    overwrite: bool = False,
) -> Tuple[str, str]:
    """
    Apply keys.json values into environment variables.

    Always sets LLM_PROVIDER and LLM_MODEL_KEY to the resolved values.
    Other variables are set when missing/placeholder unless overwrite=True.
    """
    resolved_provider, resolved_model_key = resolve_provider_model(
        keys=keys,
        preferred_provider=provider,
        preferred_model=model_key,
    )

    os.environ["LLM_PROVIDER"] = resolved_provider
    os.environ["LLM_MODEL_KEY"] = resolved_model_key

    providers = keys.get("providers", {}) if isinstance(keys, dict) else {}
    provider_cfg = providers.get(resolved_provider, {}) if isinstance(providers, dict) else {}
    if isinstance(provider_cfg, dict):
        models = provider_cfg.get("models", {})
        model_name = (
            models.get(resolved_model_key, resolved_model_key) if isinstance(models, dict) else resolved_model_key
        )

        _set_env("LLM_MODEL", str(model_name), overwrite)
        _set_env("OPENAI_API_KEY", provider_cfg.get("api_key"), overwrite)
        _set_env("OPENAI_API_BASE", provider_cfg.get("base_url"), overwrite)

    search_cfg = keys.get("search", {}) if isinstance(keys, dict) else {}
    if isinstance(search_cfg, dict):
        tavily_key = search_cfg.get("tavily_api_key") or search_cfg.get("tavily")
        serper_key = search_cfg.get("serper_api_key") or search_cfg.get("serper")
        _set_env("TAVILY_API_KEY", tavily_key, overwrite)
        _set_env("SERPER_API_KEY", serper_key, overwrite)
        _set_bool_env("BAIDU_ENABLED", search_cfg.get("baidu_enabled"), overwrite)
        _set_bool_env("SOGOU_ENABLED", search_cfg.get("sogou_enabled"), overwrite)
        _set_bool_env("DUCKDUCKGO_ENABLED", search_cfg.get("duckduckgo_enabled"), overwrite)

    return resolved_provider, resolved_model_key


def bootstrap_env(
    provider: Optional[str] = None,
    model_key: Optional[str] = None,
    overwrite: bool = False,
) -> Dict[str, Any]:
    """
    Load .env, then load keys.json and map it to environment variables.

    Returns summary metadata for optional logging/debugging.
    """
    dotenv_path = find_config_file(".env")
    dotenv_loaded = False
    if dotenv_path:
        dotenv_loaded = bool(load_dotenv(dotenv_path=dotenv_path, override=False))

    keys = load_keys_json()
    resolved_provider = None
    resolved_model_key = None
    if keys:
        resolved_provider, resolved_model_key = apply_keys_to_env(
            keys=keys,
            provider=provider,
            model_key=model_key,
            overwrite=overwrite,
        )

    return {
        "dotenv_loaded": dotenv_loaded,
        "keys_loaded": bool(keys),
        "provider": resolved_provider,
        "model_key": resolved_model_key,
    }

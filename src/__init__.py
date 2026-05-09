"""SwarmSearch - Multi-Agent Deep Research System."""

__version__ = "0.2.0"
__author__ = "SwarmSearch Team"

from .utils.env_loader import bootstrap_env

# Load .env and keys.json as early as possible for all import paths.
bootstrap_env()

from .tools.search import SearchManager

__all__ = [
    "SearchManager",
]

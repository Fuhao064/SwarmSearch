"""SwarmSearch Agent Package.

This package contains the swarm agent implementation for SwarmSearch.
"""

from .base import (
    BaseAgent,
    AgentContext,
    AgentResult,
    AgentCapability,
    AgentMetrics,
    HandoffRequest,
    HandoffResult,
    HandoffReason,
)
from .handoff import (
    HandoffManager,
    HandoffRecord,
    HandoffStatus,
)
from .shared_memory import (
    SharedMemory,
    MemoryEntry,
    MemoryAccessLog,
)
from .context import (
    AgentContext,
    ResearchFinding,
    AgentTask,
)

__all__ = [
    # Base classes
    "BaseAgent",
    "AgentContext",
    "AgentResult",
    "AgentCapability",
    "AgentMetrics",
    "HandoffRequest",
    "HandoffResult",
    "HandoffReason",
    # Handoff management
    "HandoffManager",
    "HandoffRecord",
    "HandoffStatus",
    # Shared memory
    "SharedMemory",
    "MemoryEntry",
    "MemoryAccessLog",
    # Context
    "AgentContext",
    "ResearchFinding",
    "AgentTask",
]

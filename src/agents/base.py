"""Base agent classes for SwarmSearch swarm agent pattern."""

from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional, Callable, Set
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
import asyncio


class HandoffReason(Enum):
    """Reasons for agent handoff."""
    SPECIALIZATION_NEEDED = "specialization_needed"
    WORKFLOW_NEXT = "workflow_next"
    DEEP_DIVE_REQUIRED = "deep_dive_required"
    VALIDATION_NEEDED = "validation_needed"
    COMPLETION = "completion"
    ERROR_RECOVERY = "error_recovery"


@dataclass
class AgentCapability:
    """Represents an agent capability."""
    name: str
    description: str
    input_types: List[str]
    output_types: List[str]
    complexity: str = "medium"  # low, medium, high


@dataclass
class AgentMetrics:
    """Metrics for agent performance tracking."""
    total_executions: int = 0
    successful_executions: int = 0
    failed_executions: int = 0
    average_execution_time: float = 0.0
    handoffs_initiated: int = 0
    handoffs_received: int = 0
    last_execution_time: Optional[str] = None

    def record_execution(self, success: bool, duration: float):
        """Record execution metrics."""
        self.total_executions += 1
        if success:
            self.successful_executions += 1
        else:
            self.failed_executions += 1

        # Update rolling average
        self.average_execution_time = (
            (self.average_execution_time * (self.total_executions - 1) + duration)
            / self.total_executions
        )
        self.last_execution_time = datetime.now().isoformat()


@dataclass
class AgentContext:
    """Context passed to agents during execution."""
    query: str
    shared_memory: Dict[str, Any]
    findings: List[Dict[str, Any]]
    handoff_history: List[Dict[str, Any]]
    metadata: Dict[str, Any] = field(default_factory=dict)
    agent_start_time: Optional[datetime] = None

    def get_elapsed_time(self) -> float:
        """Get elapsed time since agent started."""
        if self.agent_start_time:
            return (datetime.now() - self.agent_start_time).total_seconds()
        return 0.0


@dataclass
class AgentResult:
    """Result returned by agent execution."""
    success: bool
    output: Any
    context_updates: Dict[str, Any]
    message: str = ""
    execution_time: float = 0.0
    confidence: float = 0.0


@dataclass
class HandoffRequest:
    """Request to handoff to another agent."""
    from_agent: str
    to_agent: str
    reason: HandoffReason
    reason_description: str
    context_summary: str
    deliverables: Dict[str, Any]
    priority: int = 1
    estimated_effort: str = "medium"
    handoff_id: Optional[str] = None
    timestamp: Optional[str] = None

    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now().isoformat()


@dataclass
class HandoffResult:
    """Result of a handoff operation."""
    success: bool
    handoff_id: str
    from_agent: str
    to_agent: str
    context_transferred: Dict[str, Any]
    message: str
    timestamp: str


class BaseAgent(ABC):
    """Base class for all swarm agents."""

    def __init__(
        self,
        name: str,
        instructions: str,
        tools: Optional[List[Callable]] = None,
        llm_config: Optional[Dict[str, Any]] = None,
        handoff_options: Optional[List[str]] = None
    ):
        self.name = name
        self.instructions = instructions
        self.tools = tools or []
        self.llm_config = llm_config or {}
        self.handoff_options = handoff_options or []
        self.metrics = AgentMetrics()
        self.capabilities: List[AgentCapability] = []

        # Register default capabilities
        self._register_capabilities()

    def _register_capabilities(self):
        """Register agent capabilities. Override in subclasses."""
        pass

    @abstractmethod
    async def execute(self, context: AgentContext) -> AgentResult:
        """Execute the agent's main task."""
        pass

    async def should_handoff(
        self,
        context: AgentContext,
        result: AgentResult
    ) -> Optional[HandoffRequest]:
        """Determine if agent should handoff to another agent."""
        # Default implementation - no handoff
        return None

    async def prepare_deliverables(
        self,
        context: AgentContext
    ) -> Dict[str, Any]:
        """Prepare deliverables for handoff."""
        return {
            "agent_name": self.name,
            "findings_summary": {
                "total_findings": len(context.findings),
                "topics_covered": list(set(
                    f.get("topic", "") for f in context.findings
                ))
            },
            "shared_memory_keys": list(context.shared_memory.keys()),
            "handoff_count": len(context.handoff_history),
            "execution_metadata": context.metadata
        }

    async def receive_handoff(
        self,
        handoff_context: Dict[str, Any]
    ) -> bool:
        """Prepare agent to receive a handoff."""
        # Default implementation - just acknowledge
        return True

    def get_capabilities(self) -> List[AgentCapability]:
        """Get agent capabilities."""
        return self.capabilities.copy()

    def can_handle(self, task_type: str) -> bool:
        """Check if agent can handle a task type."""
        return any(
            cap.name == task_type for cap in self.capabilities
        )

    def get_metrics(self) -> AgentMetrics:
        """Get agent metrics."""
        return self.metrics

    def update_metrics(self, success: bool, duration: float):
        """Update agent metrics."""
        self.metrics.record_execution(success, duration)

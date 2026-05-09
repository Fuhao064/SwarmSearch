"""Base agent classes for SwarmSearch swarm agent pattern."""

from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional, Callable, Set
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
import asyncio
import logging

logger = logging.getLogger(__name__)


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
    next_steps: str = ""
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
        self.shared_memory = None  # Will be set by swarm manager

        # Register default capabilities
        self._register_capabilities()

    def _register_capabilities(self):
        """Register agent capabilities. Override in subclasses."""
        pass

    @abstractmethod
    async def execute(self, context: "AgentContext") -> AgentResult:
        """Execute the agent's main task."""
        pass

    async def should_handoff(
        self,
        context: "AgentContext",
        result: AgentResult
    ) -> Optional[HandoffRequest]:
        """Determine if agent should handoff to another agent."""
        # Default implementation - no handoff
        return None

    async def prepare_deliverables(
        self,
        context: "AgentContext"
    ) -> Dict[str, Any]:
        """Prepare deliverables for handoff."""
        findings = getattr(context, "findings", [])
        shared_memory = getattr(context, "shared_memory", {})
        handoff_history = getattr(context, "handoff_history", [])
        metadata = getattr(context, "metadata", {})

        # Get shared_memory keys safely
        shared_keys = []
        if hasattr(shared_memory, "keys"):
            try:
                if asyncio.iscoroutinefunction(shared_memory.keys):
                    # Skip async keys for now
                    shared_keys = []
                else:
                    shared_keys = list(shared_memory.keys())
            except Exception:
                shared_keys = []

        # Get topics from findings
        topics = []
        for f in findings:
            if isinstance(f, dict):
                topics.append(f.get("topic", ""))
            elif hasattr(f, "topic"):
                topics.append(getattr(f, "topic", ""))

        return {
            "agent_name": self.name,
            "findings_summary": {
                "total_findings": len(findings),
                "topics_covered": list(set(topics))
            },
            "shared_memory_keys": shared_keys,
            "handoff_count": len(handoff_history),
            "execution_metadata": metadata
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

    async def _call_llm(self, prompt: str, system_prompt: Optional[str] = None) -> str:
        """
        Helper to call the configured LLM with 429 retry.
        """
        from langchain_openai import ChatOpenAI
        from langchain_core.messages import HumanMessage, SystemMessage
        import os

        provider = self.llm_config.get("provider") or os.getenv("LLM_PROVIDER", "openai")
        model = self.llm_config.get("model") or os.getenv("LLM_MODEL", "gpt-4o")
        api_key = self.llm_config.get("api_key") or os.getenv("OPENAI_API_KEY")
        base_url = self.llm_config.get("base_url") or os.getenv("OPENAI_API_BASE")

        llm = ChatOpenAI(
            model=model,
            openai_api_key=api_key,
            openai_api_base=base_url,
            temperature=0.3,
            timeout=180,
            max_retries=0  # we handle retries ourselves
        )

        messages = [
            SystemMessage(content=system_prompt or self.instructions),
            HumanMessage(content=prompt)
        ]

        max_attempts = 5
        for attempt in range(max_attempts):
            try:
                response = await llm.ainvoke(messages)
                return response.content
            except Exception as e:
                err_str = str(e)
                is_429 = "429" in err_str or "too_many_requests" in err_str.lower() or "rate_limit" in err_str.lower()
                if is_429 and attempt < max_attempts - 1:
                    delay = min(2 ** attempt * 2, 30)  # 2, 4, 8, 16, 30s
                    logger.warning("LLM 429 rate limited, retrying in %ds (attempt %d/%d)", delay, attempt + 1, max_attempts)
                    await asyncio.sleep(delay)
                    continue
                raise

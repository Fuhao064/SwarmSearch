"""Context management for swarm agents."""

from typing import Dict, Any, List, Optional, Set
from dataclasses import dataclass, field
from datetime import datetime
import asyncio
import copy

from .shared_memory import SharedMemory


@dataclass
class ResearchFinding:
    """A research finding contributed by an agent."""
    topic: str
    content: str
    confidence: float
    sources: List[str] = field(default_factory=list)
    contributed_by: str = ""
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "topic": self.topic,
            "content": self.content,
            "confidence": self.confidence,
            "sources": self.sources,
            "contributed_by": self.contributed_by,
            "timestamp": self.timestamp,
            "metadata": self.metadata
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ResearchFinding":
        """Create from dictionary."""
        return cls(
            topic=data.get("topic", ""),
            content=data.get("content", ""),
            confidence=data.get("confidence", 0.0),
            sources=data.get("sources", []),
            contributed_by=data.get("contributed_by", ""),
            timestamp=data.get("timestamp", datetime.now().isoformat()),
            metadata=data.get("metadata", {})
        )


@dataclass
class AgentTask:
    """A task assigned to an agent."""
    task_id: str
    task_type: str
    description: str
    parameters: Dict[str, Any] = field(default_factory=dict)
    assigned_by: str = ""
    assigned_to: str = ""
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    status: str = "pending"  # pending, in_progress, completed, failed, cancelled
    result: Optional[Any] = None
    error: Optional[str] = None

    def mark_started(self):
        """Mark task as started."""
        self.status = "in_progress"
        self.started_at = datetime.now().isoformat()

    def mark_completed(self, result: Any):
        """Mark task as completed."""
        self.status = "completed"
        self.completed_at = datetime.now().isoformat()
        self.result = result

    def mark_failed(self, error: str):
        """Mark task as failed."""
        self.status = "failed"
        self.completed_at = datetime.now().isoformat()
        self.error = error


class AgentContext:
    """Context passed to agents during execution."""

    def __init__(
        self,
        query: str,
        shared_memory: SharedMemory,
        agent_name: str = "",
        metadata: Optional[Dict[str, Any]] = None
    ):
        self.query = query
        self.shared_memory = shared_memory
        self.agent_name = agent_name
        self.metadata = metadata or {}
        self.agent_start_time = datetime.now()

        # Initialize state (async loading done in load_async())
        self._findings: List[ResearchFinding] = []
        self._handoff_history: List[Dict[str, Any]] = []

    def _load_state(self):
        """Load state from shared memory."""
        loop = asyncio.get_event_loop()
        if loop.is_running():
            self._findings = []
        else:
            findings_data = loop.run_until_complete(
                self.shared_memory.read("findings", self.agent_name, [])
            )
            self._findings = [
                ResearchFinding.from_dict(f) for f in findings_data
            ]

        # Load handoff history
        self._handoff_history: List[Dict[str, Any]] = []

    def clone_for(self, agent_name: str, metadata_overrides: Optional[Dict[str, Any]] = None) -> "AgentContext":
        """Create a shallow clone for a specific agent.

        The clone shares the same SharedMemory instance (agents communicate
        through shared memory) but has its own agent_name, metadata,
        findings list, and handoff_history list.
        """
        cloned = AgentContext(
            query=self.query,
            shared_memory=self.shared_memory,  # shared intentionally
            agent_name=agent_name,
            metadata={**self.metadata, **(metadata_overrides or {})}
        )
        cloned._findings = list(self._findings)
        cloned._handoff_history = list(self._handoff_history)
        cloned.agent_start_time = datetime.now()
        return cloned

    async def load_async(self):
        """Asynchronously load state from shared memory."""
        # Load findings
        findings_data = await self.shared_memory.read("findings", self.agent_name, [])
        self._findings = [ResearchFinding.from_dict(f) for f in findings_data]

        # Load handoff history
        self._handoff_history = await self.shared_memory.read(
            "handoff_history", self.agent_name, []
        )

    @property
    def findings(self) -> List[ResearchFinding]:
        """Get research findings."""
        return self._findings.copy()

    @property
    def handoff_history(self) -> List[Dict[str, Any]]:
        """Get handoff history."""
        return self._handoff_history.copy()

    async def add_finding(self, finding: ResearchFinding) -> bool:
        """Add a research finding."""
        finding.contributed_by = self.agent_name
        finding.timestamp = datetime.now().isoformat()

        # Read existing findings from shared memory first to avoid overwriting
        # findings written by other agents (important for parallel execution)
        existing = await self.shared_memory.read("findings", self.agent_name, [])
        if existing:
            existing_findings = [ResearchFinding.from_dict(f) for f in existing]
            # Merge: keep existing + add new (avoid duplicates by timestamp+topic)
            seen = {(f.topic, f.contributed_by) for f in existing_findings}
            self._findings = existing_findings
            if (finding.topic, finding.contributed_by) not in seen:
                self._findings.append(finding)
        else:
            self._findings.append(finding)

        # Persist to shared memory
        findings_data = [f.to_dict() for f in self._findings]
        await self.shared_memory.write(
            "findings",
            findings_data,
            self.agent_name
        )
        return True

    async def record_handoff(self, handoff_data: Dict[str, Any]):
        """Record a handoff in history."""
        handoff_data["recorded_at"] = datetime.now().isoformat()
        handoff_data["recorded_by"] = self.agent_name
        self._handoff_history.append(handoff_data)

        # Persist to shared memory
        await self.shared_memory.write(
            "handoff_history",
            self._handoff_history,
            self.agent_name
        )

    def get_elapsed_time(self) -> float:
        """Get elapsed time since agent started."""
        return (datetime.now() - self.agent_start_time).total_seconds()

    def get_summary(self) -> Dict[str, Any]:
        """Get a summary of the context."""
        return {
            "query": self.query,
            "agent_name": self.agent_name,
            "elapsed_time": self.get_elapsed_time(),
            "findings_count": len(self._findings),
            "handoffs_count": len(self._handoff_history),
            "metadata": self.metadata
        }

    async def create_snapshot(self) -> Dict[str, Any]:
        """Create a snapshot of the current context state."""
        return {
            "query": self.query,
            "agent_name": self.agent_name,
            "agent_start_time": self.agent_start_time.isoformat(),
            "findings": [f.to_dict() for f in self._findings],
            "handoff_history": self._handoff_history,
            "metadata": self.metadata,
            "shared_memory_keys": await self.shared_memory.get_keys(self.agent_name),
            "snapshot_timestamp": datetime.now().isoformat()
        }

    @classmethod
    async def from_snapshot(
        cls,
        snapshot: Dict[str, Any],
        shared_memory: SharedMemory
    ) -> "AgentContext":
        """Restore context from a snapshot."""
        ctx = cls(
            query=snapshot["query"],
            shared_memory=shared_memory,
            agent_name=snapshot.get("agent_name", ""),
            metadata=snapshot.get("metadata", {})
        )

        # Restore findings
        ctx._findings = [
            ResearchFinding.from_dict(f)
            for f in snapshot.get("findings", [])
        ]

        # Restore handoff history
        ctx._handoff_history = snapshot.get("handoff_history", [])

        # Restore start time
        if "agent_start_time" in snapshot:
            ctx.agent_start_time = datetime.fromisoformat(snapshot["agent_start_time"])

        return ctx

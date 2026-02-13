"""Handoff mechanism for agent-to-agent transfers."""

from typing import Dict, Any, List, Optional, Callable
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
import asyncio
import uuid

from .base import (
    HandoffRequest, HandoffResult, HandoffReason,
    AgentContext, BaseAgent
)


class HandoffStatus(Enum):
    """Status of a handoff operation."""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class HandoffRecord:
    """Record of a handoff operation."""
    handoff_id: str
    request: HandoffRequest
    status: HandoffStatus
    result: Optional[HandoffResult] = None
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    completed_at: Optional[str] = None
    error_message: Optional[str] = None


class HandoffManager:
    """Manages handoffs between agents in the swarm."""

    def __init__(self):
        self.agent_registry: Dict[str, BaseAgent] = {}
        self.handoff_history: List[HandoffRecord] = []
        self.pending_handoffs: Dict[str, HandoffRecord] = {}
        self._lock = asyncio.Lock()
        self._handoff_counter = 0

        # Callbacks for handoff events
        self._pre_handoff_callbacks: List[Callable[[HandoffRequest], None]] = []
        self._post_handoff_callbacks: List[Callable[[HandoffResult], None]] = []

    def register_agent(self, agent: BaseAgent) -> bool:
        """Register an agent with the handoff manager."""
        if agent.name in self.agent_registry:
            return False
        self.agent_registry[agent.name] = agent
        return True

    def unregister_agent(self, agent_name: str) -> bool:
        """Unregister an agent from the handoff manager."""
        if agent_name in self.agent_registry:
            del self.agent_registry[agent_name]
            return True
        return False

    def get_agent(self, agent_name: str) -> Optional[BaseAgent]:
        """Get a registered agent by name."""
        return self.agent_registry.get(agent_name)

    def list_agents(self) -> List[str]:
        """List all registered agent names."""
        return list(self.agent_registry.keys())

    async def request_handoff(
        self,
        request: HandoffRequest
    ) -> HandoffResult:
        """Process a handoff request."""
        async with self._lock:
            self._handoff_counter += 1
            handoff_id = f"h_{self._handoff_counter:06d}_{uuid.uuid4().hex[:8]}"
            request.handoff_id = handoff_id

        # Create handoff record
        record = HandoffRecord(
            handoff_id=handoff_id,
            request=request,
            status=HandoffStatus.PENDING
        )

        # Store in pending
        self.pending_handoffs[handoff_id] = record

        # Execute pre-handoff callbacks
        for callback in self._pre_handoff_callbacks:
            try:
                callback(request)
            except Exception:
                pass  # Ignore callback errors

        # Execute the handoff
        try:
            record.status = HandoffStatus.IN_PROGRESS
            result = await self._execute_handoff(record)
            record.result = result
            record.status = HandoffStatus.COMPLETED if result.success else HandoffStatus.FAILED
            record.completed_at = datetime.now().isoformat()
        except Exception as e:
            result = HandoffResult(
                success=False,
                handoff_id=handoff_id,
                from_agent=request.from_agent,
                to_agent=request.to_agent,
                context_transferred={},
                message=f"Handoff execution failed: {str(e)}",
                timestamp=datetime.now().isoformat()
            )
            record.result = result
            record.status = HandoffStatus.FAILED
            record.error_message = str(e)
            record.completed_at = datetime.now().isoformat()

        # Move from pending to history
        if handoff_id in self.pending_handoffs:
            del self.pending_handoffs[handoff_id]
        self.handoff_history.append(record)

        # Execute post-handoff callbacks
        for callback in self._post_handoff_callbacks:
            try:
                callback(result)
            except Exception:
                pass  # Ignore callback errors

        return result

    async def _execute_handoff(
        self,
        record: HandoffRecord
    ) -> HandoffResult:
        """Execute the actual handoff operation."""
        request = record.request

        # Validate target agent exists
        if request.to_agent not in self.agent_registry:
            return HandoffResult(
                success=False,
                handoff_id=record.handoff_id,
                from_agent=request.from_agent,
                to_agent=request.to_agent,
                context_transferred={},
                message=f"Target agent '{request.to_agent}' not registered",
                timestamp=datetime.now().isoformat()
            )

        # Get target agent
        target_agent = self.agent_registry[request.to_agent]

        # Prepare context for transfer
        context_transferred = {
            "handoff_id": record.handoff_id,
            "from_agent": request.from_agent,
            "to_agent": request.to_agent,
            "reason": request.reason.value,
            "reason_description": request.reason_description,
            "context_summary": request.context_summary,
            "deliverables": request.deliverables,
            "next_steps": request.next_steps,
            "timestamp": datetime.now().isoformat()
        }

        # Notify target agent to prepare for handoff
        try:
            received = await target_agent.receive_handoff(context_transferred)
            if not received:
                return HandoffResult(
                    success=False,
                    handoff_id=record.handoff_id,
                    from_agent=request.from_agent,
                    to_agent=request.to_agent,
                    context_transferred=context_transferred,
                    message=f"Target agent '{request.to_agent}' refused handoff",
                    timestamp=datetime.now().isoformat()
                )
        except Exception as e:
            return HandoffResult(
                success=False,
                handoff_id=record.handoff_id,
                from_agent=request.from_agent,
                to_agent=request.to_agent,
                context_transferred=context_transferred,
                message=f"Target agent preparation failed: {str(e)}",
                timestamp=datetime.now().isoformat()
            )

        return HandoffResult(
            success=True,
            handoff_id=record.handoff_id,
            from_agent=request.from_agent,
            to_agent=request.to_agent,
            context_transferred=context_transferred,
            message=f"Successfully handed off from {request.from_agent} to {request.to_agent}",
            timestamp=datetime.now().isoformat()
        )

    def get_handoff_history(
        self,
        agent_name: Optional[str] = None
    ) -> List[HandoffRecord]:
        """Get handoff history, optionally filtered by agent."""
        if agent_name:
            return [
                record for record in self.handoff_history
                if record.request.from_agent == agent_name
                or record.request.to_agent == agent_name
            ]
        return self.handoff_history

    def get_pending_handoffs(self) -> Dict[str, HandoffRecord]:
        """Get pending handoffs."""
        return self.pending_handoffs.copy()

    def get_agent_statistics(self, agent_name: str) -> Dict[str, Any]:
        """Get handoff statistics for an agent."""
        history = self.get_handoff_history(agent_name)

        incoming = [h for h in history if h.request.to_agent == agent_name]
        outgoing = [h for h in history if h.request.from_agent == agent_name]
        successful = [h for h in history if h.status == HandoffStatus.COMPLETED]

        # Calculate average handoff time
        completion_times = []
        for record in history:
            if record.completed_at and record.created_at:
                try:
                    start = datetime.fromisoformat(record.created_at)
                    end = datetime.fromisoformat(record.completed_at)
                    completion_times.append((end - start).total_seconds())
                except (ValueError, TypeError):
                    pass

        avg_time = sum(completion_times) / len(completion_times) if completion_times else 0

        return {
            "agent_name": agent_name,
            "total_handoffs": len(history),
            "incoming": len(incoming),
            "outgoing": len(outgoing),
            "successful": len(successful),
            "failed": len([h for h in history if h.status == HandoffStatus.FAILED]),
            "success_rate": len(successful) / len(history) if history else 0,
            "average_handoff_time": avg_time,
            "recent_handoffs": [
                {
                    "handoff_id": h.handoff_id,
                    "from_agent": h.request.from_agent,
                    "to_agent": h.request.to_agent,
                    "status": h.status.value,
                    "created_at": h.created_at
                }
                for h in history[-5:]
            ]
        }

    def add_pre_handoff_callback(self, callback: Callable[[HandoffRequest], None]):
        """Add a callback to be called before handoff."""
        self._pre_handoff_callbacks.append(callback)

    def add_post_handoff_callback(self, callback: Callable[[HandoffResult], None]):
        """Add a callback to be called after handoff."""
        self._post_handoff_callbacks.append(callback)

    def clear_history(self):
        """Clear handoff history."""
        self.handoff_history = []

    def get_swarm_statistics(self) -> Dict[str, Any]:
        """Get statistics for the entire swarm."""
        all_history = self.handoff_history
        agents = self.list_agents()

        # Calculate metrics
        total_handoffs = len(all_history)
        successful = len([h for h in all_history if h.status == HandoffStatus.COMPLETED])
        failed = len([h for h in all_history if h.status == HandoffStatus.FAILED])

        # Most active agents
        agent_activity = {}
        for record in all_history:
            for agent in [record.request.from_agent, record.request.to_agent]:
                agent_activity[agent] = agent_activity.get(agent, 0) + 1

        most_active = sorted(agent_activity.items(), key=lambda x: x[1], reverse=True)[:5]

        return {
            "total_agents": len(agents),
            "registered_agents": agents,
            "total_handoffs": total_handoffs,
            "successful_handoffs": successful,
            "failed_handoffs": failed,
            "success_rate": successful / total_handoffs if total_handoffs > 0 else 0,
            "pending_handoffs": len(self.pending_handoffs),
            "most_active_agents": [
                {"agent": agent, "handoffs": count}
                for agent, count in most_active
            ],
            "agent_statistics": {
                agent: self.get_agent_statistics(agent)
                for agent in agents
            }
        }

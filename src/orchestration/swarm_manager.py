"""Swarm Manager - Manages the agent swarm and coordinates research."""

from typing import Dict, Any, List, Optional, Type
import asyncio
from datetime import datetime

from ..agents.base import BaseAgent, AgentResult
from ..agents.context import AgentContext
from ..agents.handoff import HandoffManager
from ..agents.shared_memory import SharedMemory


class SwarmManager:
    """
    Swarm Manager - Central coordinator for the agent swarm.

    Responsibilities:
    1. Manage agent registration and lifecycle
    2. Coordinate research tasks
    3. Handle agent handoffs
    4. Monitor swarm health and performance
    5. Manage shared resources
    """

    def __init__(self):
        self.agents: Dict[str, BaseAgent] = {}
        self.handoff_manager = HandoffManager()
        self.shared_memory = SharedMemory(namespace="swarm")
        self.active_research: Dict[str, Any] = {}
        self.metrics = {
            "total_research_sessions": 0,
            "successful_completions": 0,
            "failed_sessions": 0,
            "total_agent_executions": 0
        }

    def register_agent(self, agent: BaseAgent) -> bool:
        """Register an agent with the swarm."""
        if agent.name in self.agents:
            return False

        self.agents[agent.name] = agent
        self.handoff_manager.register_agent(agent)

        # Set shared memory for agent
        agent.shared_memory = self.shared_memory

        return True

    def unregister_agent(self, agent_name: str) -> bool:
        """Unregister an agent from the swarm."""
        if agent_name not in self.agents:
            return False

        del self.agents[agent_name]
        self.handoff_manager.unregister_agent(agent_name)

        return True

    def get_agent(self, agent_name: str) -> Optional[BaseAgent]:
        """Get an agent by name."""
        return self.agents.get(agent_name)

    def list_agents(self) -> List[str]:
        """List all registered agent names."""
        return list(self.agents.keys())

    async def execute_research(
        self,
        query: str,
        starting_agent: str = "MasterAgent",
        max_iterations: int = 10,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Execute a research session using the swarm.

        Args:
            query: The research query
            starting_agent: Name of the agent to start with
            max_iterations: Maximum number of agent handoffs
            metadata: Additional metadata for the session

        Returns:
            Research results dictionary
        """
        session_id = f"research_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        progress_callback = (metadata or {}).get("progress_callback")

        def emit_progress(event: str, **payload):
            if not callable(progress_callback):
                return
            progress_payload = {
                "event": event,
                "timestamp": datetime.now().isoformat(),
                "session_id": session_id,
                **payload,
            }
            try:
                progress_callback(progress_payload)
            except Exception:
                pass

        # Initialize research session
        self.active_research[session_id] = {
            "session_id": session_id,
            "query": query,
            "status": "running",
            "started_at": datetime.now().isoformat(),
            "current_agent": starting_agent,
            "iterations": 0,
            "max_iterations": max_iterations,
            "handoff_history": [],
            "metadata": metadata or {}
        }

        self.metrics["total_research_sessions"] += 1
        emit_progress("session_started", query=query, starting_agent=starting_agent)

        try:
            # Create initial context
            context = AgentContext(
                query=query,
                shared_memory=self.shared_memory,
                agent_name=starting_agent,
                metadata={"session_id": session_id, **(metadata or {})}
            )

            await context.load_async()

            # Execute research workflow
            current_agent_name = starting_agent
            iteration = 0

            while iteration < max_iterations:
                # Get current agent
                agent = self.agents.get(current_agent_name)
                if not agent:
                    raise ValueError(f"Agent {current_agent_name} not found")

                # Update session state
                self.active_research[session_id]["current_agent"] = current_agent_name
                self.active_research[session_id]["iterations"] = iteration

                # Execute agent
                emit_progress("agent_started", agent=current_agent_name, iteration=iteration)
                result = await agent.execute(context)
                self.metrics["total_agent_executions"] += 1
                emit_progress(
                    "agent_completed",
                    agent=current_agent_name,
                    iteration=iteration,
                    success=result.success,
                    message=result.message,
                )

                # Check for handoff
                handoff_request = await agent.should_handoff(context, result)

                if handoff_request:
                    # Execute handoff
                    handoff_result = await self.handoff_manager.request_handoff(handoff_request)

                    # Record handoff
                    self.active_research[session_id]["handoff_history"].append({
                        "iteration": iteration,
                        "from_agent": handoff_request.from_agent,
                        "to_agent": handoff_request.to_agent,
                        "success": handoff_result.success,
                        "timestamp": datetime.now().isoformat()
                    })

                    if handoff_result.success:
                        # Switch to next agent
                        current_agent_name = handoff_request.to_agent

                        # Update context with handoff info
                        await context.record_handoff({
                            "from_agent": handoff_request.from_agent,
                            "to_agent": handoff_request.to_agent,
                            "reason": handoff_request.reason.value,
                            "handoff_id": handoff_result.handoff_id
                        })
                    else:
                        # Handoff failed, stop iteration
                        emit_progress(
                            "handoff_failed",
                            from_agent=handoff_request.from_agent,
                            to_agent=handoff_request.to_agent,
                            iteration=iteration,
                        )
                        break
                else:
                    # No handoff requested, check if we should continue
                    if current_agent_name == "ReportWriterAgent" and result.success:
                        # Report writer completed, we're done
                        break
                    if current_agent_name == "MasterAgent":
                        # MasterAgent executes the full delegated workflow in a single run.
                        break

                iteration += 1

            # Get final report
            final_report = await self.shared_memory.read(
                "final_report",
                "ReportWriterAgent",
                None
            ) or {}

            has_valid_report = (
                isinstance(final_report, dict)
                and bool(str(final_report.get("markdown", "")).strip())
            )
            if not has_valid_report:
                raise RuntimeError(
                    "Research completed without generating a valid final report."
                )

            # Mark session as complete
            self.active_research[session_id]["status"] = "completed"
            self.active_research[session_id]["completed_at"] = datetime.now().isoformat()
            self.metrics["successful_completions"] += 1
            emit_progress(
                "session_completed",
                iterations=iteration,
                report_word_count=final_report.get("word_count", 0),
            )

            return {
                "session_id": session_id,
                "status": "completed",
                "query": query,
                "iterations": iteration,
                "final_report": final_report,
                "handoff_history": self.active_research[session_id]["handoff_history"],
                "completed_at": datetime.now().isoformat()
            }

        except Exception as e:
            # Mark session as failed
            self.active_research[session_id]["status"] = "failed"
            self.active_research[session_id]["error"] = str(e)
            self.active_research[session_id]["failed_at"] = datetime.now().isoformat()
            self.metrics["failed_sessions"] += 1
            emit_progress("session_failed", error=str(e))

            return {
                "session_id": session_id,
                "status": "failed",
                "query": query,
                "error": str(e),
                "failed_at": datetime.now().isoformat()
            }

    def get_session_status(self, session_id: str) -> Optional[Dict[str, Any]]:
        """Get the status of a research session."""
        return self.active_research.get(session_id)

    def get_metrics(self) -> Dict[str, Any]:
        """Get swarm metrics."""
        return {
            **self.metrics,
            "registered_agents": len(self.agents),
            "agent_names": list(self.agents.keys()),
            "active_sessions": len([s for s in self.active_research.values()
                                    if s.get("status") == "running"]),
            "completed_sessions": self.metrics["successful_completions"],
            "failed_sessions": self.metrics["failed_sessions"]
        }

"""Swarm Manager - Manages the agent swarm and coordinates research."""

from typing import Dict, Any, List, Optional, Type
import asyncio
import logging
import os
from datetime import datetime

from ..agents.base import BaseAgent, AgentResult
from ..agents.context import AgentContext
from ..agents.handoff import HandoffManager
from ..agents.shared_memory import SharedMemory
from ..utils.helpers import invoke_progress_callback

logger = logging.getLogger(__name__)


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

    def _get_agent_timeout(self, agent_name: str, max_iterations: int) -> float:
        """
        Get per-agent execution timeout in seconds.

        MasterAgent orchestrates the full specialist workflow in a single call,
        so it requires a much longer timeout than regular agents.
        """
        if agent_name == "MasterAgent":
            # Default to 15 minutes; allow override by env.
            default_master = max(900.0, float(max_iterations) * 120.0)
            return float(os.getenv("MASTER_AGENT_TIMEOUT", str(default_master)))

        # Default timeout for non-master agents.
        return float(os.getenv("AGENT_EXEC_TIMEOUT", "180"))

    async def execute_research(
        self,
        query: str,
        starting_agent: str = "MasterAgent",
        max_iterations: int = 10,
        metadata: Optional[Dict[str, Any]] = None,
        research_mode: str = "deep"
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
            invoke_progress_callback(progress_callback, progress_payload)

        # Inject research_mode into metadata
        effective_metadata = dict(metadata or {})
        effective_metadata["research_mode"] = research_mode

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
            "metadata": effective_metadata
        }

        self.metrics["total_research_sessions"] += 1
        emit_progress("session_started", query=query, starting_agent=starting_agent)

        try:
            # Create initial context
            logger.debug("Creating initial context...")
            context = AgentContext(
                query=query,
                shared_memory=self.shared_memory,
                agent_name=starting_agent,
                metadata={"session_id": session_id, **effective_metadata}
            )

            logger.debug("Loading async context...")
            await context.load_async()

            # Execute research workflow
            current_agent_name = starting_agent
            iteration = 0

            logger.debug("Starting research workflow, max_iterations=%d", max_iterations)

            while iteration < max_iterations:
                logger.debug("=== Iteration %d/%d ===", iteration + 1, max_iterations)
                logger.debug("Current agent: %s", current_agent_name)

                # Get current agent
                agent = self.agents.get(current_agent_name)
                if not agent:
                    raise ValueError(f"Agent {current_agent_name} not found")
                logger.debug("Agent found: %s", agent.name)

                # Update session state
                self.active_research[session_id]["current_agent"] = current_agent_name
                self.active_research[session_id]["iterations"] = iteration

                # Execute agent
                logger.debug("Calling agent.execute()...")
                emit_progress("agent_started", agent=current_agent_name, iteration=iteration)

                try:
                    agent_timeout = self._get_agent_timeout(current_agent_name, max_iterations)
                    result = await asyncio.wait_for(
                        agent.execute(context),
                        timeout=agent_timeout
                    )
                    logger.debug("Agent.execute() completed")
                except asyncio.TimeoutError:
                    logger.error(
                        "Agent %s timed out after %.1fs!",
                        current_agent_name,
                        self._get_agent_timeout(current_agent_name, max_iterations)
                    )
                    raise

                self.metrics["total_agent_executions"] += 1
                logger.debug("Agent result success: %s", result.success)
                emit_progress(
                    "agent_completed",
                    agent=current_agent_name,
                    iteration=iteration,
                    success=result.success,
                    message=result.message,
                )

                # Check for handoff
                logger.debug("Checking for handoff...")
                handoff_request = await agent.should_handoff(context, result)

                if handoff_request:
                    logger.debug("Handoff requested: %s -> %s", handoff_request.from_agent, handoff_request.to_agent)
                    # Execute handoff
                    handoff_result = await self.handoff_manager.request_handoff(handoff_request)
                    logger.debug("Handoff result: %s", handoff_result.success)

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
                        logger.debug("Switching to agent: %s", current_agent_name)

                        # Update context with handoff info
                        await context.record_handoff({
                            "from_agent": handoff_request.from_agent,
                            "to_agent": handoff_request.to_agent,
                            "reason": handoff_request.reason.value,
                            "handoff_id": handoff_result.handoff_id
                        })
                    else:
                        # Handoff failed, stop iteration
                        logger.debug("Handoff failed!")
                        emit_progress(
                            "handoff_failed",
                            from_agent=handoff_request.from_agent,
                            to_agent=handoff_request.to_agent,
                            iteration=iteration,
                        )
                        break
                else:
                    logger.debug("No handoff requested")
                    # No handoff requested. If a valid final report already exists,
                    # stop immediately instead of re-running the full workflow.
                    if result.success:
                        final_report_snapshot = await self.shared_memory.read(
                            "final_report",
                            current_agent_name,
                            None
                        )
                        has_valid_report = (
                            isinstance(final_report_snapshot, dict)
                            and bool(str(final_report_snapshot.get("markdown", "")).strip())
                        )
                        if has_valid_report:
                            iteration += 1
                            self.active_research[session_id]["iterations"] = iteration
                            logger.debug("Valid final report detected, finishing workflow")
                            break

                    # ReportWriter is expected to be terminal even if report is not valid.
                    if current_agent_name == "ReportWriterAgent" and result.success:
                        iteration += 1
                        self.active_research[session_id]["iterations"] = iteration
                        logger.debug("ReportWriterAgent completed, finishing")
                        break

                iteration += 1
                logger.debug("Moving to next iteration: %d", iteration)

            # Get final report
            logger.debug("Reading final report from shared memory...")
            final_report = await self.shared_memory.read(
                "final_report",
                "ReportWriterAgent",
                None
            ) or {}

            logger.debug("Final report type: %s", type(final_report))
            has_valid_report = (
                isinstance(final_report, dict)
                and bool(str(final_report.get("markdown", "")).strip())
            )
            logger.debug("Has valid report: %s", has_valid_report)
            if not has_valid_report:
                logger.debug("Report content: %s...", str(final_report)[:200])
                raise RuntimeError(
                    "Research completed without generating a valid final report."
                )

            # Mark session as complete
            logger.debug("Marking session as complete...")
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

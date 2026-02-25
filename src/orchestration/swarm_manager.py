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
            print(f"[DEBUG] Creating initial context...", flush=True)
            context = AgentContext(
                query=query,
                shared_memory=self.shared_memory,
                agent_name=starting_agent,
                metadata={"session_id": session_id, **(metadata or {})}
            )

            print(f"[DEBUG] Loading async context...", flush=True)
            await context.load_async()

            # Execute research workflow
            current_agent_name = starting_agent
            iteration = 0

            print(f"[DEBUG] Starting research workflow, max_iterations={max_iterations}", flush=True)

            while iteration < max_iterations:
                print(f"\n[DEBUG] === Iteration {iteration + 1}/{max_iterations} ===", flush=True)
                print(f"[DEBUG] Current agent: {current_agent_name}", flush=True)

                # Get current agent
                agent = self.agents.get(current_agent_name)
                if not agent:
                    raise ValueError(f"Agent {current_agent_name} not found")
                print(f"[DEBUG] Agent found: {agent.name}", flush=True)

                # Update session state
                self.active_research[session_id]["current_agent"] = current_agent_name
                self.active_research[session_id]["iterations"] = iteration

                # Execute agent
                print(f"[DEBUG] Calling agent.execute()...", flush=True)
                emit_progress("agent_started", agent=current_agent_name, iteration=iteration)

                try:
                    result = await asyncio.wait_for(
                        agent.execute(context),
                        timeout=120.0  # 2 minutes timeout per agent
                    )
                    print(f"[DEBUG] Agent.execute() completed", flush=True)
                except asyncio.TimeoutError:
                    print(f"[ERROR] Agent {current_agent_name} timed out after 120s!", flush=True)
                    raise

                self.metrics["total_agent_executions"] += 1
                print(f"[DEBUG] Agent result success: {result.success}", flush=True)
                emit_progress(
                    "agent_completed",
                    agent=current_agent_name,
                    iteration=iteration,
                    success=result.success,
                    message=result.message,
                )

                # Check for handoff
                print(f"[DEBUG] Checking for handoff...", flush=True)
                handoff_request = await agent.should_handoff(context, result)

                if handoff_request:
                    print(f"[DEBUG] Handoff requested: {handoff_request.from_agent} -> {handoff_request.to_agent}", flush=True)
                    # Execute handoff
                    handoff_result = await self.handoff_manager.request_handoff(handoff_request)
                    print(f"[DEBUG] Handoff result: {handoff_result.success}", flush=True)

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
                        print(f"[DEBUG] Switching to agent: {current_agent_name}", flush=True)

                        # Update context with handoff info
                        await context.record_handoff({
                            "from_agent": handoff_request.from_agent,
                            "to_agent": handoff_request.to_agent,
                            "reason": handoff_request.reason.value,
                            "handoff_id": handoff_result.handoff_id
                        })
                    else:
                        # Handoff failed, stop iteration
                        print(f"[DEBUG] Handoff failed!", flush=True)
                        emit_progress(
                            "handoff_failed",
                            from_agent=handoff_request.from_agent,
                            to_agent=handoff_request.to_agent,
                            iteration=iteration,
                        )
                        break
                else:
                    print(f"[DEBUG] No handoff requested", flush=True)
                    # No handoff requested, check if we should continue
                    if current_agent_name == "ReportWriterAgent" and result.success:
                        print(f"[DEBUG] ReportWriterAgent completed, finishing", flush=True)
                        # Report writer completed, we're done
                        break

                iteration += 1
                print(f"[DEBUG] Moving to next iteration: {iteration}", flush=True)

            # Get final report
            print(f"[DEBUG] Reading final report from shared memory...", flush=True)
            final_report = await self.shared_memory.read(
                "final_report",
                "ReportWriterAgent",
                None
            ) or {}

            print(f"[DEBUG] Final report type: {type(final_report)}", flush=True)
            has_valid_report = (
                isinstance(final_report, dict)
                and bool(str(final_report.get("markdown", "")).strip())
            )
            print(f"[DEBUG] Has valid report: {has_valid_report}", flush=True)
            if not has_valid_report:
                print(f"[DEBUG] Report content: {str(final_report)[:200]}...", flush=True)
                raise RuntimeError(
                    "Research completed without generating a valid final report."
                )

            # Mark session as complete
            print(f"[DEBUG] Marking session as complete...", flush=True)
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

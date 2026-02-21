"""Master Agent - Coordinates all specialist agents in the swarm."""

from typing import Dict, Any, List, Optional, Callable
from dataclasses import dataclass, field
from datetime import datetime
import asyncio

from .base import (
    BaseAgent, AgentResult, AgentCapability,
    HandoffRequest, HandoffReason
)
from .context import AgentContext
from .handoff import HandoffManager
from .shared_memory import SharedMemory


@dataclass
class TaskAssignment:
    """Task assigned to a specialist agent."""
    task_id: str
    task_type: str
    description: str
    agent_name: str
    parameters: Dict[str, Any] = field(default_factory=dict)
    priority: int = 1
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    status: str = "pending"  # pending, in_progress, completed, failed
    result: Optional[Any] = None
    error: Optional[str] = None


class MasterAgent(BaseAgent):
    """
    Master Agent - Coordinates the entire swarm of specialist agents.

    Responsibilities:
    1. Analyze user research requirements
    2. Decide which specialist agents to use
    3. Monitor research progress
    4. Coordinate information flow between agents
    5. Integrate final research results
    """

    def __init__(
        self,
        handoff_manager: HandoffManager,
        shared_memory: SharedMemory,
        llm_config: Optional[Dict[str, Any]] = None
    ):
        instructions = """You are the Master Agent, the coordinator of a swarm of specialized research agents.

Your role is to:
1. Analyze the user's research query and understand their needs
2. Create a strategic plan for completing the research
3. Delegate tasks to appropriate specialist agents
4. Monitor progress and ensure quality
5. Integrate results from all agents into a cohesive research output

Available specialist agents:
- QueryAnalystAgent: Analyzes queries, extracts key concepts and entities
- SearchExecutorAgent: Executes searches across multiple sources
- SourceValidatorAgent: Validates source credibility and information accuracy
- InformationSynthesizerAgent: Integrates findings and identifies patterns
- DeepResearcherAgent: Performs recursive deep research on complex topics
- ReportWriterAgent: Generates final comprehensive reports

When delegating tasks, provide clear instructions and expected outputs.
Always track task completion and verify results before proceeding."""

        super().__init__(
            name="MasterAgent",
            instructions=instructions,
            tools=[],
            llm_config=llm_config
        )

        self.handoff_manager = handoff_manager
        self.shared_memory = shared_memory
        self.specialist_agents: Dict[str, str] = {}  # task_type -> agent_name
        self.task_assignments: Dict[str, TaskAssignment] = {}
        self.research_plan: List[Dict[str, Any]] = []
        self.current_phase: str = "idle"

    def _register_capabilities(self):
        """Register Master Agent capabilities."""
        self.capabilities.extend([
            AgentCapability(
                name="task_coordination",
                description="Coordinate tasks across multiple specialist agents",
                input_types=["research_query", "task_list"],
                output_types=["execution_plan", "task_assignments"],
                complexity="high"
            ),
            AgentCapability(
                name="progress_monitoring",
                description="Monitor research progress and agent performance",
                input_types=["agent_status", "task_status"],
                output_types=["progress_report", "alerts"],
                complexity="medium"
            ),
            AgentCapability(
                name="result_integration",
                description="Integrate findings from multiple agents",
                input_types=["research_findings", "agent_outputs"],
                output_types=["integrated_report", "quality_assessment"],
                complexity="high"
            )
        ])

    async def execute(self, context: AgentContext) -> AgentResult:
        """
        Execute the Master Agent's coordination logic.

        This is the main entry point for the Master Agent.
        It analyzes the query, creates a plan, and delegates to specialist agents.
        """
        start_time = datetime.now()
        self.current_phase = "analyzing"

        try:
            # Store the query in shared memory
            await self.shared_memory.write(
                "original_query",
                context.query,
                self.name
            )

            # Create research plan
            self.current_phase = "planning"
            await self._create_research_plan(context)

            # Execute the plan by delegating to specialist agents
            self.current_phase = "executing"
            execution_result = await self._execute_research_plan(context)

            # Integrate results
            self.current_phase = "integrating"
            final_output = await self._integrate_results(context, execution_result)

            duration = (datetime.now() - start_time).total_seconds()

            self.current_phase = "completed"

            return AgentResult(
                success=True,
                output=final_output,
                context_updates={
                    "research_plan": self.research_plan,
                    "task_assignments": len(self.task_assignments),
                    "execution_result": execution_result
                },
                message=f"Successfully coordinated research with {len(self.task_assignments)} tasks",
                execution_time=duration,
                confidence=execution_result.get("confidence", 0.7)
            )

        except Exception as e:
            duration = (datetime.now() - start_time).total_seconds()

            return AgentResult(
                success=False,
                output=None,
                context_updates={
                    "error": str(e),
                    "phase": self.current_phase
                },
                message=f"Master Agent failed in {self.current_phase} phase: {str(e)}",
                execution_time=duration,
                confidence=0.0
            )

    async def _create_research_plan(self, context: AgentContext):
        """Create a research plan based on the query."""
        # For now, use a predefined workflow
        # In a more advanced implementation, this would use an LLM to generate a plan

        self.research_plan = [
            {
                "phase": 1,
                "name": "query_analysis",
                "agent": "QueryAnalystAgent",
                "description": "Analyze the research query",
                "dependencies": []
            },
            {
                "phase": 2,
                "name": "initial_search",
                "agent": "SearchExecutorAgent",
                "description": "Execute initial search",
                "dependencies": ["query_analysis"]
            },
            {
                "phase": 3,
                "name": "source_validation",
                "agent": "SourceValidatorAgent",
                "description": "Validate sources",
                "dependencies": ["initial_search"]
            },
            {
                "phase": 4,
                "name": "synthesis",
                "agent": "InformationSynthesizerAgent",
                "description": "Synthesize findings",
                "dependencies": ["source_validation"]
            },
            {
                "phase": 5,
                "name": "deep_research",
                "agent": "DeepResearcherAgent",
                "description": "Deep research if needed",
                "dependencies": ["synthesis"],
                "conditional": True
            },
            {
                "phase": 6,
                "name": "report_writing",
                "agent": "ReportWriterAgent",
                "description": "Generate final report",
                "dependencies": ["deep_research"]
            }
        ]

        # Store plan in shared memory
        await self.shared_memory.write(
            "research_plan",
            self.research_plan,
            self.name
        )

    async def _execute_research_plan(
        self,
        context: AgentContext
    ) -> Dict[str, Any]:
        """Execute the research plan by delegating to specialist agents."""
        completed_tasks = []
        failed_tasks = []

        for task_def in self.research_plan:
            # Check if task should be skipped (conditional)
            if task_def.get("conditional", False):
                # For now, always run conditional tasks
                pass

            # Create task assignment
            task_id = f"task_{task_def['phase']}_{task_def['name']}"
            assignment = TaskAssignment(
                task_id=task_id,
                task_type=task_def['name'],
                description=task_def['description'],
                agent_name=task_def['agent'],
                parameters={"phase": task_def['phase']}
            )

            self.task_assignments[task_id] = assignment

            # Delegate to specialist agent via handoff
            try:
                await self._delegate_to_specialist(
                    context,
                    assignment,
                    task_def['agent']
                )
                assignment.status = "completed"
                completed_tasks.append(task_id)
            except Exception as e:
                assignment.status = "failed"
                assignment.error = str(e)
                failed_tasks.append(task_id)
                # Continue with next task even if one fails

        return {
            "completed_tasks": completed_tasks,
            "failed_tasks": failed_tasks,
            "total_tasks": len(self.task_assignments),
            "confidence": len(completed_tasks) / len(self.task_assignments) if self.task_assignments else 0.0
        }

    async def _delegate_to_specialist(
        self,
        context: AgentContext,
        assignment: TaskAssignment,
        target_agent_name: str
    ):
        """Delegate a task to a specialist agent via handoff."""
        # Prepare deliverables for handoff
        deliverables = {
            "task_assignment": {
                "task_id": assignment.task_id,
                "task_type": assignment.task_type,
                "description": assignment.description,
                "parameters": assignment.parameters
            },
            "query": context.query,
            "research_plan_phase": assignment.parameters.get("phase", 0)
        }

        # Create handoff request
        handoff_request = HandoffRequest(
            from_agent=self.name,
            to_agent=target_agent_name,
            reason=HandoffReason.WORKFLOW_NEXT,
            reason_description=f"Delegate {assignment.task_type} task to specialist",
            context_summary=f"Research query: {context.query[:100]}... Phase: {assignment.parameters.get('phase', 0)}",
            deliverables=deliverables,
            next_steps=f"Execute {assignment.task_type} and report results",
            priority=assignment.priority
        )

        # Execute handoff
        result = await self.handoff_manager.request_handoff(handoff_request)

        if not result.success:
            raise Exception(f"Handoff failed: {result.message}")

        # Record handoff in context
        await context.record_handoff({
            "handoff_id": result.handoff_id,
            "from_agent": self.name,
            "to_agent": target_agent_name,
            "task_id": assignment.task_id,
            "success": result.success
        })

    async def _integrate_results(
        self,
        context: AgentContext,
        execution_result: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Integrate results from all specialist agents."""
        # Get all findings from shared memory
        findings = await context.shared_memory.get_all(
            context.agent_name,
            tag="finding"
        )

        # Get final report if available
        final_report = await context.shared_memory.read(
            "final_report",
            context.agent_name,
            None
        )

        return {
            "original_query": context.query,
            "research_plan": self.research_plan,
            "execution_summary": execution_result,
            "findings_count": len(findings),
            "final_report": final_report,
            "completed_at": datetime.now().isoformat()
        }

    async def should_handoff(
        self,
        context: AgentContext,
        result: AgentResult
    ) -> Optional[HandoffRequest]:
        """Master Agent typically doesn't handoff - it orchestrates."""
        return None

    def get_progress_report(self) -> Dict[str, Any]:
        """Get a progress report of current research."""
        return {
            "current_phase": self.current_phase,
            "research_plan": self.research_plan,
            "task_assignments": {
                task_id: {
                    "status": assignment.status,
                    "agent": assignment.agent_name,
                    "task_type": assignment.task_type
                }
                for task_id, assignment in self.task_assignments.items()
            }
        }

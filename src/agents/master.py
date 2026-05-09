"""Master Agent - Coordinates all specialist agents in the swarm."""

from typing import Dict, Any, List, Optional, Callable
from dataclasses import dataclass, field
from datetime import datetime
import asyncio
import logging
import os

from .base import (
    BaseAgent, AgentResult, AgentCapability,
    HandoffRequest, HandoffReason
)
from .context import AgentContext
from .handoff import HandoffManager
from .shared_memory import SharedMemory
from ..utils.helpers import invoke_progress_callback

logger = logging.getLogger(__name__)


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
        instructions = """你是主控智能体（Master Agent），负责协调整个专业研究智能体群体。

你的职责是：
1. 分析用户的研究查询并理解他们的需求
2. 制定完成研究的战略计划
3. 将任务委派给合适的专业智能体
4. 监控进度并确保质量
5. 整合所有智能体的结果，形成连贯的研究成果

可用的专业智能体：
- QueryAnalystAgent：分析查询，提取关键概念和实体
- SearchExecutorAgent：在多个来源执行搜索
- SourceValidatorAgent：验证来源可信度和信息准确性
- InformationSynthesizerAgent：整合发现并识别模式
- RedTeamAgent：质疑和验证综合发现
- DeepResearcherAgent：对复杂主题进行递归深度研究
- ReportWriterAgent：生成最终综合报告

委派任务时，提供清晰的指令和预期输出。
始终跟踪任务完成情况，并在继续之前验证结果。"""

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

    def _emit_progress(self, context: AgentContext, event: str, **payload):
        """Emit progress event if callback exists in context metadata."""
        progress_callback = context.metadata.get("progress_callback")
        if not callable(progress_callback):
            return
        progress_payload = {
            "event": event,
            "timestamp": datetime.now().isoformat(),
            "agent": self.name,
            **payload,
        }
        invoke_progress_callback(progress_callback, progress_payload)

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
        """Execute the Master Agent's coordination logic."""
        logger.debug("MasterAgent.execute() started")
        start_time = datetime.now()
        self.current_phase = "analyzing"

        try:
            # Store the query in shared memory
            await self.shared_memory.write("original_query", context.query, self.name)

            # Create research plan
            self.current_phase = "planning"
            await self._create_research_plan(context)
            logger.debug("Research plan created with %d phases", len(self.research_plan))

            # Execute the plan
            self.current_phase = "executing"
            execution_result = await self._execute_research_plan(context)

            # Integrate results
            self.current_phase = "integrating"
            final_output = await self._integrate_results(context, execution_result)

            duration = (datetime.now() - start_time).total_seconds()
            self.current_phase = "completed"
            logger.debug("MasterAgent.execute() completed in %.1fs", duration)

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
                context_updates={"error": str(e), "phase": self.current_phase},
                message=f"Master Agent failed in {self.current_phase} phase: {str(e)}",
                execution_time=duration,
                confidence=0.0
            )

    async def _create_research_plan(self, context: AgentContext):
        """Create a research plan based on the mode."""
        mode = context.metadata.get("research_mode", "deep")

        if mode == "quick":
            # Quick mode: 4 phases, search first then validate+synthesize in parallel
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
                    "name": "search_execution",
                    "agent": "SearchExecutorAgent",
                    "description": "Execute search across multiple sources",
                    "dependencies": ["query_analysis"]
                },
                {
                    "phase": 3,
                    "name": "parallel_validation_synthesis",
                    "agents": [
                        "SourceValidatorAgent",
                        "InformationSynthesizerAgent",
                    ],
                    "description": "Validate sources and synthesize findings in parallel",
                    "dependencies": ["search_execution"],
                    "parallel": True
                },
                {
                    "phase": 4,
                    "name": "report_writing",
                    "agent": "ReportWriterAgent",
                    "description": "Generate final report",
                    "dependencies": ["parallel_validation_synthesis"]
                },
            ]
        else:
            # Deep mode: 7 phases, sequential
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
                    "name": "red_team_validation",
                    "agent": "RedTeamAgent",
                    "description": "Red team validation of synthesized findings",
                    "dependencies": ["synthesis"],
                    "conditional": True,
                    "config": {"max_debate_rounds": 2, "confidence_threshold": 0.7}
                },
                {
                    "phase": 6,
                    "name": "deep_research",
                    "agent": "DeepResearcherAgent",
                    "description": "Deep research if needed",
                    "dependencies": ["red_team_validation"],
                    "conditional": True
                },
                {
                    "phase": 7,
                    "name": "report_writing",
                    "agent": "ReportWriterAgent",
                    "description": "Generate final report",
                    "dependencies": ["deep_research"]
                }
            ]

        # Store plan in shared memory
        await self.shared_memory.write("research_plan", self.research_plan, self.name)

    async def _execute_research_plan(self, context: AgentContext) -> Dict[str, Any]:
        """Execute the research plan by delegating to specialist agents."""
        logger.debug("Executing research plan with %d phases", len(self.research_plan))
        completed_tasks = []
        failed_tasks = []

        enable_red_team = context.metadata.get("enable_red_team", True)

        for task_def in self.research_plan:
            logger.debug("Phase %d: %s", task_def["phase"], task_def["name"])

            # Check if task should be skipped
            if task_def.get("conditional", False):
                if task_def.get("name") == "red_team_validation" and not enable_red_team:
                    logger.debug("Skipping red team validation (disabled)")
                    continue

            # Parallel task group
            if task_def.get("parallel", False):
                self._emit_progress(
                    context, "task_started",
                    task_id=f"task_{task_def['phase']}_parallel",
                    task_name=task_def["name"],
                    target_agent="multiple",
                    phase=task_def["phase"],
                )
                try:
                    result = await self._delegate_parallel(
                        context, task_def["agents"], task_def
                    )
                    completed_tasks.append(f"task_{task_def['phase']}_parallel")
                    self._emit_progress(
                        context, "task_completed",
                        task_id=f"task_{task_def['phase']}_parallel",
                        task_name=task_def["name"],
                        completed=result.get("completed_tasks", []),
                        failed=result.get("failed_tasks", []),
                    )
                except Exception as e:
                    logger.error("Parallel delegation failed: %s", e)
                    failed_tasks.append(f"task_{task_def['phase']}_parallel")
                continue

            # Sequential task
            task_id = f"task_{task_def['phase']}_{task_def['name']}"
            assignment = TaskAssignment(
                task_id=task_id,
                task_type=task_def['name'],
                description=task_def['description'],
                agent_name=task_def['agent'],
                parameters={"phase": task_def['phase']}
            )
            self.task_assignments[task_id] = assignment

            self._emit_progress(
                context, "task_started",
                task_id=task_id,
                task_name=task_def["name"],
                target_agent=task_def["agent"],
                phase=task_def["phase"],
            )

            try:
                await self._delegate_to_specialist(context, assignment, task_def['agent'])
                assignment.status = "completed"
                completed_tasks.append(task_id)
                self._emit_progress(
                    context, "task_completed",
                    task_id=task_id,
                    task_name=task_def["name"],
                    target_agent=task_def["agent"],
                )
            except Exception as e:
                logger.error("Task %s failed: %s", task_def["name"], e)
                assignment.status = "failed"
                assignment.error = str(e)
                failed_tasks.append(task_id)
                self._emit_progress(
                    context, "task_failed",
                    task_id=task_id,
                    task_name=task_def["name"],
                    target_agent=task_def["agent"],
                    error=str(e),
                )

        return {
            "completed_tasks": completed_tasks,
            "failed_tasks": failed_tasks,
            "total_tasks": len(self.task_assignments) + (1 if any(t.get("parallel") for t in self.research_plan) else 0),
            "confidence": len(completed_tasks) / max(len(completed_tasks) + len(failed_tasks), 1)
        }

    async def _delegate_parallel(
        self,
        context: AgentContext,
        agent_names: List[str],
        task_def: Dict[str, Any],
        max_concurrency: int = 5
    ) -> Dict[str, Any]:
        """Delegate to multiple specialist agents in parallel."""
        semaphore = asyncio.Semaphore(max_concurrency)
        specialist_timeout = float(os.getenv("SPECIALIST_TIMEOUT", "120"))

        async def _run_one(agent_name: str):
            async with semaphore:
                # Clone context for each parallel agent
                cloned_context = context.clone_for(
                    agent_name,
                    metadata_overrides={
                        "task_assignment": {
                            "task_id": f"task_{task_def['phase']}_{agent_name}",
                            "task_type": task_def["name"],
                            "description": task_def["description"],
                        },
                        "research_plan_phase": task_def["phase"],
                    }
                )

                target_agent = self.handoff_manager.get_agent(agent_name)
                if target_agent is None:
                    return agent_name, AgentResult(
                        success=False, output=None, context_updates={},
                        message=f"Agent {agent_name} not found"
                    )

                self._emit_progress(
                    context, "specialist_started",
                    task_id=f"task_{task_def['phase']}_{agent_name}",
                    specialist=agent_name,
                )

                try:
                    result = await asyncio.wait_for(
                        target_agent.execute(cloned_context),
                        timeout=specialist_timeout,
                    )
                    self._emit_progress(
                        context, "specialist_completed" if result.success else "specialist_failed",
                        task_id=f"task_{task_def['phase']}_{agent_name}",
                        specialist=agent_name,
                        message=result.message,
                    )
                    return agent_name, result
                except asyncio.TimeoutError:
                    logger.warning("Agent %s timed out after %.0fs", agent_name, specialist_timeout)
                    self._emit_progress(
                        context, "specialist_timeout",
                        task_id=f"task_{task_def['phase']}_{agent_name}",
                        specialist=agent_name,
                    )
                    return agent_name, AgentResult(
                        success=False, output=None, context_updates={},
                        message=f"{agent_name} timed out"
                    )

        results = await asyncio.gather(
            *[_run_one(name) for name in agent_names],
            return_exceptions=True
        )

        completed = []
        failed = []
        for item in results:
            if isinstance(item, Exception):
                failed.append(str(item))
            else:
                name, result = item
                if result.success:
                    completed.append(name)
                else:
                    failed.append(f"{name}: {result.message}")

        return {
            "completed_tasks": completed,
            "failed_tasks": failed,
            "confidence": len(completed) / len(agent_names) if agent_names else 0.0
        }

    async def _delegate_to_specialist(
        self,
        context: AgentContext,
        assignment: TaskAssignment,
        target_agent_name: str
    ):
        """Delegate a task to a specialist agent."""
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

        result = await self.handoff_manager.request_handoff(handoff_request)
        if not result.success:
            raise Exception(f"Handoff failed: {result.message}")

        target_agent = self.handoff_manager.get_agent(target_agent_name)
        if target_agent is None:
            raise Exception(f"Target agent not available: {target_agent_name}")

        # Use cloned context instead of mutating the original
        cloned_context = context.clone_for(
            target_agent_name,
            metadata_overrides={
                "task_assignment": deliverables["task_assignment"],
                "research_plan_phase": deliverables["research_plan_phase"],
            }
        )

        assignment.started_at = datetime.now().isoformat()
        self._emit_progress(
            context, "specialist_started",
            task_id=assignment.task_id,
            specialist=target_agent_name,
        )

        try:
            if target_agent_name == "ReportWriterAgent":
                specialist_timeout = float(os.getenv("REPORT_WRITER_TIMEOUT", "600"))
            else:
                specialist_timeout = float(os.getenv("SPECIALIST_TIMEOUT", "120"))

            specialist_result = await asyncio.wait_for(
                target_agent.execute(cloned_context),
                timeout=specialist_timeout,
            )

            if not specialist_result.success:
                assignment.status = "failed"
                assignment.error = specialist_result.message
                self._emit_progress(
                    context, "specialist_failed",
                    task_id=assignment.task_id,
                    specialist=target_agent_name,
                    error=specialist_result.message,
                )
                raise Exception(f"{target_agent_name} execution failed: {specialist_result.message}")

            assignment.result = specialist_result.output
            assignment.completed_at = datetime.now().isoformat()
            self._emit_progress(
                context, "specialist_completed",
                task_id=assignment.task_id,
                specialist=target_agent_name,
                message=specialist_result.message,
            )
        except asyncio.TimeoutError:
            assignment.status = "failed"
            assignment.error = f"{target_agent_name} timed out"
            self._emit_progress(
                context, "specialist_timeout",
                task_id=assignment.task_id,
                specialist=target_agent_name,
            )
            raise Exception(f"{target_agent_name} execution timed out")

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
        findings = await context.shared_memory.get_all(
            context.agent_name,
            tag="finding"
        )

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

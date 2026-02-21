"""LangGraph builder for SwarmSearch."""

from typing import Dict, Any, Literal
from langgraph.graph import StateGraph, END

from ..models.state import ResearchState, ResearchConfig
from ..tools.search import SearchManager
from ..nodes.decomposer import QueryDecomposer
from ..nodes.searcher import SearchExecutor
from ..nodes.synthesizer import Synthesizer
from ..nodes.evaluator import Evaluator
from ..nodes.finalizer import Finalizer


class ResearchGraphBuilder:
    """Builds the LangGraph for research workflow."""

    def __init__(self, config: ResearchConfig, search_manager: SearchManager):
        self.config = config
        self.search_manager = search_manager

        # Initialize nodes
        self.decomposer = QueryDecomposer(config)
        self.search_executor = SearchExecutor(search_manager)
        self.synthesizer = Synthesizer(config)
        self.evaluator = Evaluator(config)
        self.finalizer = Finalizer(config)

    def _create_decompose_node(self):
        """Create the query decomposition node."""
        async def decompose_node(state: ResearchState) -> ResearchState:
            print(f"\n{'='*50}")
            print(f"Iteration {state.iteration + 1}/{state.max_iterations}")
            print(f"{'='*50}")

            if state.iteration == 0 and not state.sub_queries:
                # 第一次迭代，执行初始分解
                print("Decomposing query...")
                state = await self.decomposer.decompose(state)
                print(f"Created {len(state.sub_queries)} sub-queries")
            else:
                # 后续迭代：处理递归研究 - 从 gaps 创建子查询
                print("Checking for research gaps...")
                state = await self.decomposer.handle_recursive_decomposition(state)

            # 设置当前阶段为 decompose，表示已完成分解阶段
            state.metadata["current_phase"] = "decompose"
            return state

        return decompose_node

    def _create_search_node(self):
        """Create the search execution node."""
        async def search_node(state: ResearchState) -> ResearchState:
            state = await self.search_executor.execute(state)
            state.metadata["current_phase"] = "search"
            return state

        return search_node

    def _create_synthesize_node(self):
        """Create the synthesis node."""
        async def synthesize_node(state: ResearchState) -> ResearchState:
            state = await self.synthesizer.synthesize(state)
            state.metadata["current_phase"] = "synthesize"
            return state

        return synthesize_node

    def _create_evaluate_node(self):
        """Create the evaluation node."""
        async def evaluate_node(state: ResearchState) -> ResearchState:
            state, decision = await self.evaluator.evaluate(state)
            # Store decision in state metadata
            state.metadata["decision"] = decision
            # 在完成一个完整周期后增加迭代计数
            state.iteration += 1
            # 设置当前阶段为 evaluate
            state.metadata["current_phase"] = "evaluate"
            return state

        return evaluate_node

    def _create_finalize_node(self):
        """Create the finalization node."""
        async def finalize_node(state: ResearchState) -> ResearchState:
            state = await self.finalizer.finalize(state)
            state.metadata["current_phase"] = "finalize"
            return state

        return finalize_node

    def _get_next_step(self, state: ResearchState) -> Literal["decompose", "search", "synthesize", "evaluate", "finalize"]:
        """Determine the next step in the workflow."""
        # Check if we need to finalize
        if state.completed:
            return "finalize"

        # Check iteration limit
        if state.iteration >= state.max_iterations:
            print(f"Max iterations ({state.max_iterations}) reached. Finalizing...")
            return "finalize"

        # Check confidence threshold
        if state.confidence_score >= self.config.min_confidence_score:
            print(f"Confidence threshold ({self.config.min_confidence_score}) met. Finalizing...")
            return "finalize"

        # Get current phase to determine next step
        current_phase = state.metadata.get("current_phase", "init")
        decision = state.metadata.get("decision", "continue")

        # Phase-based routing
        if current_phase == "init":
            # Starting point - need to decompose
            return "decompose"

        elif current_phase == "decompose":
            # Just finished decomposing, need to search
            if state.active_queries:
                return "search"
            else:
                # No active queries to search, skip to evaluate
                return "evaluate"

        elif current_phase == "search":
            # Just finished searching, need to synthesize
            return "synthesize"

        elif current_phase == "synthesize":
            # Just finished synthesizing, need to evaluate
            return "evaluate"

        elif current_phase == "evaluate":
            # Just finished evaluating, check decision
            if decision == "finalize":
                return "finalize"
            elif decision == "deep_dive":
                # Reset decision to avoid loop
                state.metadata["decision"] = "continue"
                return "decompose"
            else:  # continue
                # Continue with another iteration
                # Reset decision for next cycle
                state.metadata["decision"] = "continue"
                return "decompose"

        # Default fallback
        return "finalize"

    def build(self) -> StateGraph:
        """Build the research workflow graph."""
        # Create the state graph
        workflow = StateGraph(ResearchState)

        # Add nodes
        workflow.add_node("decompose", self._create_decompose_node())
        workflow.add_node("search", self._create_search_node())
        workflow.add_node("synthesize", self._create_synthesize_node())
        workflow.add_node("evaluate", self._create_evaluate_node())
        workflow.add_node("finalize", self._create_finalize_node())

        # Define conditional edges
        def route_next(state: ResearchState):
            return self._get_next_step(state)

        # Add edges
        workflow.set_entry_point("decompose")

        # Conditional routing from each node
        for node in ["decompose", "search", "synthesize", "evaluate"]:
            workflow.add_conditional_edges(
                node,
                route_next,
                {
                    "decompose": "decompose",
                    "search": "search",
                    "synthesize": "synthesize",
                    "evaluate": "evaluate",
                    "finalize": "finalize"
                }
            )

        # End after finalize
        workflow.add_edge("finalize", END)

        return workflow.compile()


def create_research_graph(config: ResearchConfig, search_manager: SearchManager):
    """Factory function to create a research graph."""
    builder = ResearchGraphBuilder(config, search_manager)
    return builder.build()

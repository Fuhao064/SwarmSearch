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
        async def decompose_node(state: ResearchState) -> Dict[str, Any]:
            print(f"\n{'='*50}")
            print(f"Iteration {state.iteration + 1}/{state.max_iterations}")
            print(f"{'='*50}")

            if state.iteration == 0:
                print("Decomposing query...")
                state = await self.decomposer.decompose(state)
                print(f"Created {len(state.sub_queries)} sub-queries")
            else:
                # Handle recursive research - create sub-queries from gaps
                from ..nodes.evaluator import Evaluator
                evaluator = Evaluator(self.config)
                gaps = evaluator.identify_gaps(state)

                if gaps:
                    print(f"Identified {len(gaps)} gaps for deep dive...")
                    state.sub_queries.extend(gaps)
                    state.active_queries = gaps
                else:
                    print("No significant gaps identified.")

            state.iteration += 1
            return state

        return decompose_node

    def _create_search_node(self):
        """Create the search execution node."""
        async def search_node(state: ResearchState) -> Dict[str, Any]:
            state = await self.search_executor.execute(state)
            return state

        return search_node

    def _create_synthesize_node(self):
        """Create the synthesis node."""
        async def synthesize_node(state: ResearchState) -> Dict[str, Any]:
            state = await self.synthesizer.synthesize(state)
            return state

        return synthesize_node

    def _create_evaluate_node(self):
        """Create the evaluation node."""
        async def evaluate_node(state: ResearchState) -> Dict[str, Any]:
            state, decision = await self.evaluator.evaluate(state)
            # Store decision in state metadata
            state.metadata["decision"] = decision
            return state

        return evaluate_node

    def _create_finalize_node(self):
        """Create the finalization node."""
        async def finalize_node(state: ResearchState) -> Dict[str, Any]:
            state = await self.finalizer.finalize(state)
            return state

        return finalize_node

    def _get_next_step(self, state: ResearchState) -> Literal["decompose", "search", "synthesize", "evaluate", "finalize"]:
        """Determine the next step in the workflow."""
        # Check if we need to finalize
        if state.completed:
            return "finalize"

        # Check iteration limit
        if state.iteration >= state.max_iterations:
            return "finalize"

        # Check confidence threshold
        if state.confidence_score >= self.config.min_confidence_score:
            return "finalize"

        # Determine next step based on current state
        if state.metadata.get("decision") == "deep_dive":
            return "decompose"  # Create more sub-queries
        elif not state.active_queries and not state.sub_queries:
            return "decompose"  # Need to decompose first
        elif state.active_queries:
            return "search"  # Have queries to search
        elif any(sq.completed and sq.results for sq in state.sub_queries):
            return "synthesize"  # Have results to synthesize
        else:
            return "evaluate"  # Time to evaluate progress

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

"""Evaluation node for SwarmSearch."""

from typing import List, Optional, Tuple
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI

from ..models.state import ResearchState, ResearchNote, SubQuery, ResearchConfig


class Evaluator:
    """Evaluates research progress and determines next steps."""

    def __init__(self, config: ResearchConfig):
        self.config = config
        self.llm = ChatOpenAI(
            model=config.llm_model,
            temperature=0.3,  # Lower temperature for consistent evaluation
            api_key=config.openai_api_key,
            base_url=config.openai_api_base,
        )

    async def evaluate(self, state: ResearchState) -> Tuple[ResearchState, str]:
        """
        Evaluate research progress and decide next action.

        Args:
            state: Current research state

        Returns:
            Tuple of (updated state, decision: 'continue' | 'finalize' | 'deep_dive')
        """
        # Check termination conditions
        if state.iteration >= state.max_iterations:
            print(f"Max iterations ({state.max_iterations}) reached. Finalizing...")
            return state, "finalize"

        if state.confidence_score >= self.config.min_confidence_score:
            print(f"Confidence threshold ({self.config.min_confidence_score}) met. Finalizing...")
            return state, "finalize"

        # Use LLM to evaluate progress and decide next steps
        decision = await self._evaluate_with_llm(state)

        return state, decision

    async def _evaluate_with_llm(self, state: ResearchState) -> str:
        """Use LLM to evaluate research progress."""
        # Build context from notes
        notes_context = "\n\n".join([
            f"Note {i+1}:\n{note.content[:500]}..."
            for i, note in enumerate(state.notes[-3:])  # Last 3 notes
        ])

        # Build sub-queries context
        queries_context = "\n".join([
            f"- {sq.query} (completed: {sq.completed}, results: {len(sq.results)})"
            for sq in state.sub_queries
        ])

        prompt = ChatPromptTemplate.from_messages([
            ("system", """You are a research evaluation expert. Your task is to evaluate the progress of a research task and decide the next action.

Current research status:
- Iteration: {iteration}/{max_iterations}
- Confidence score: {confidence_score:.2f}
- Sub-queries: {sub_query_count}
- Research notes: {note_count}

Decision options:
1. "continue" - Continue with current approach, gather more information
2. "finalize" - Research is sufficient, proceed to final synthesis
3. "deep_dive" - Need to explore specific sub-topics in more depth

Analyze the research progress and respond with ONLY ONE of these three words: continue, finalize, or deep_dive."""),
            ("human", """Original query: {original_query}

Sub-queries status:
{queries_context}

Recent research notes:
{notes_context}

What is your decision?""")
        ])

        chain = prompt | self.llm

        try:
            response = await chain.ainvoke({
                "original_query": state.original_query,
                "iteration": state.iteration,
                "max_iterations": state.max_iterations,
                "confidence_score": state.confidence_score,
                "sub_query_count": len(state.sub_queries),
                "note_count": len(state.notes),
                "queries_context": queries_context,
                "notes_context": notes_context
            })

            # Extract decision from response
            content = response.content.lower().strip()

            if "finalize" in content:
                return "finalize"
            elif "deep_dive" in content or "deepdive" in content:
                return "deep_dive"
            else:
                return "continue"

        except Exception as e:
            print(f"Evaluation error: {e}")
            # Default to continue on error
            return "continue"

    def identify_gaps(self, state: ResearchState) -> List[SubQuery]:
        """
        Identify gaps in research that need further investigation.

        Args:
            state: Current research state

        Returns:
            List of new sub-queries to fill gaps
        """
        gaps = []

        # Check for sub-queries with no results
        for sq in state.sub_queries:
            if sq.completed and not sq.results and sq.depth < self.config.max_depth:
                # Try a rephrased version
                gaps.append(SubQuery(
                    query=f"alternative perspective on {sq.query}",
                    purpose=f"Alternative approach to: {sq.purpose}",
                    priority=sq.priority,
                    depth=sq.depth + 1
                ))

        return gaps

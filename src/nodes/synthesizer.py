"""Synthesis node for SwarmSearch."""

from typing import List
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI

from ..models.state import ResearchState, ResearchNote, SubQuery, ResearchConfig


class Synthesizer:
    """Synthesizes search results into research notes."""

    def __init__(self, config: ResearchConfig):
        self.config = config
        self.llm = ChatOpenAI(
            model=config.llm_model,
            temperature=config.temperature,
            api_key=config.openai_api_key,
            base_url=config.openai_api_base,
        )

    def _format_search_results(self, sub_queries: List[SubQuery]) -> str:
        """Format search results for the prompt."""
        formatted = []

        for sq in sub_queries:
            if not sq.results:
                continue

            formatted.append(f"\n## Sub-query: {sq.query}")
            formatted.append(f"Purpose: {sq.purpose}\n")

            for i, result in enumerate(sq.results[:3], 1):  # Top 3 results
                content = result.content or result.snippet
                formatted.append(f"{i}. **{result.title}**")
                formatted.append(f"   URL: {result.url}")
                formatted.append(f"   Content: {content[:300]}...\n")

        return "\n".join(formatted)

    async def synthesize(self, state: ResearchState) -> ResearchState:
        """
        Synthesize search results into research notes.

        Args:
            state: Current research state

        Returns:
            Updated state with synthesized notes
        """
        # Get completed sub-queries with results
        completed_queries = [
            sq for sq in state.sub_queries
            if sq.completed and sq.results
        ]

        if not completed_queries:
            print("No completed queries with results to synthesize.")
            return state

        print(f"Synthesizing results from {len(completed_queries)} queries...")

        # Format search results for the prompt
        search_context = self._format_search_results(completed_queries)

        prompt = ChatPromptTemplate.from_messages([
            ("system", """You are a research synthesis expert. Your task is to analyze search results and extract key findings.

Guidelines:
1. Identify the main themes and insights from the search results
2. Synthesize information from multiple sources
3. Note any contradictions or gaps in the information
4. Assess the confidence level of the findings
5. Cite specific sources for key claims

Output format: Provide a structured synthesis with:
- Key Findings (bullet points)
- Confidence Assessment (High/Medium/Low with reasoning)
- Information Gaps (if any)
- Recommended Next Steps (if needed)"""),
            ("human", """Original Query: {query}

Search Results:
{search_context}

Please synthesize these findings.""")
        ])

        chain = prompt | self.llm

        try:
            response = await chain.ainvoke({
                "query": state.original_query,
                "search_context": search_context
            })

            # Create research note
            note = ResearchNote(
                topic=f"Synthesis - Iteration {state.iteration}",
                content=response.content,
                sources=[r.url for sq in completed_queries for r in sq.results],
                confidence=self._calculate_average_confidence(completed_queries)
            )

            state.notes.append(note)

            # Update confidence score
            state.confidence_score = self._calculate_overall_confidence(state)

            print(f"Synthesis completed. Current confidence: {state.confidence_score:.2f}")

        except Exception as e:
            print(f"Synthesis error: {e}")

        return state

    def _calculate_average_confidence(self, queries: List[SubQuery]) -> float:
        """Calculate average confidence from sub-queries."""
        if not queries:
            return 0.0

        total_score = 0.0
        count = 0

        for sq in queries:
            if sq.results:
                # Average relevance scores
                avg_relevance = sum(r.relevance_score for r in sq.results) / len(sq.results)
                total_score += avg_relevance
                count += 1

        return total_score / count if count > 0 else 0.0

    def _calculate_overall_confidence(self, state: ResearchState) -> float:
        """Calculate overall research confidence."""
        if not state.notes:
            return 0.0

        # Average confidence from notes
        avg_confidence = sum(n.confidence for n in state.notes) / len(state.notes)

        # Factor in iteration progress
        iteration_factor = min(state.iteration / state.max_iterations, 1.0)

        # Weighted combination
        return (avg_confidence * 0.7) + (iteration_factor * 0.3)

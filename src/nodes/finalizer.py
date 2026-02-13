"""Final synthesis node for SwarmSearch."""

from typing import List
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI

from ..models.state import ResearchState, ResearchNote, ResearchConfig


class Finalizer:
    """Generates the final research answer."""

    def __init__(self, config: ResearchConfig):
        self.config = config
        self.llm = ChatOpenAI(
            model=config.llm_model,
            temperature=0.5,  # Balanced between creativity and accuracy
            api_key=config.openai_api_key,
            base_url=config.openai_api_base,
        )

    async def finalize(self, state: ResearchState) -> ResearchState:
        """
        Generate final research answer.

        Args:
            state: Current research state

        Returns:
            Updated state with final answer
        """
        if not state.notes:
            state.final_answer = "Insufficient information to provide an answer."
            state.completed = True
            return state

        print("Generating final answer...")

        # Build comprehensive context
        research_context = self._build_research_context(state)

        prompt = ChatPromptTemplate.from_messages([
            ("system", """You are a research synthesis expert. Your task is to create a comprehensive, well-structured final answer based on the research findings.

Guidelines:
1. Provide a clear, direct answer to the original query
2. Structure the answer with appropriate sections and headings
3. Support claims with evidence from the research
4. Acknowledge any limitations or uncertainties
5. Include specific details, data points, and examples where relevant
6. Cite sources implicitly (e.g., "According to [source]...")

The answer should be comprehensive yet concise, focusing on quality insights over quantity of text."""),
            ("human", """Original Query: {original_query}

Research Context:
{research_context}

Confidence Score: {confidence_score}
Iterations Completed: {iteration}

Please provide the final comprehensive answer.""")
        ])

        chain = prompt | self.llm

        try:
            response = await chain.ainvoke({
                "original_query": state.original_query,
                "research_context": research_context,
                "confidence_score": state.confidence_score,
                "iteration": state.iteration
            })

            state.final_answer = response.content
            state.completed = True

            print("Final answer generated successfully.")

        except Exception as e:
            print(f"Error generating final answer: {e}")
            state.final_answer = f"Error generating final answer: {str(e)}"
            state.completed = True

        return state

    def _build_research_context(self, state: ResearchState) -> str:
        """Build comprehensive research context from notes and queries."""
        context_parts = []

        # Add research notes
        for i, note in enumerate(state.notes, 1):
            context_parts.append(f"\n### Research Note {i}: {note.topic}\n")
            context_parts.append(note.content)
            context_parts.append(f"\nConfidence: {note.confidence:.2f}")

        # Add search results summary
        context_parts.append("\n\n### Search Results Summary\n")
        for sq in state.sub_queries:
            if sq.results:
                context_parts.append(f"\nQuery: {sq.query}")
                context_parts.append(f"Results: {len(sq.results)} sources")
                for r in sq.results[:2]:  # Top 2 results per query
                    context_parts.append(f"  - {r.title} ({r.url})")

        return "\n".join(context_parts)

    async def create_interim_summary(self, state: ResearchState) -> str:
        """Create an interim summary for the current iteration."""
        if not state.notes:
            return "No research notes available yet."

        prompt = ChatPromptTemplate.from_messages([
            ("system", "Create a brief summary of current research progress."),
            ("human", "Query: {query}\n\nNotes:\n{notes}\n\nProvide a brief progress summary.")
        ])

        chain = prompt | self.llm

        notes_text = "\n\n".join([n.content[:500] for n in state.notes[-2:]])

        try:
            response = await chain.ainvoke({
                "query": state.original_query,
                "notes": notes_text
            })
            return response.content
        except Exception as e:
            return f"Error creating summary: {str(e)}"

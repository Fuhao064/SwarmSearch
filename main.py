"""
SwarmSearch - Deep Research System using LangGraph

A multi-step research system that decomposes complex queries,
searches for information, synthesizes findings, and generates
comprehensive answers.
"""

import asyncio
import os
import sys
from datetime import datetime
from typing import Optional

from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "src"))

from src.models.state import ResearchState, ResearchConfig
from src.tools.search import SearchManager
from src.graph.builder import create_research_graph
from src.utils.helpers import Timer


class SwarmSearch:
    """Main class for the SwarmSearch research system."""

    def __init__(
        self,
        config: Optional[ResearchConfig] = None,
        search_manager: Optional[SearchManager] = None
    ):
        """
        Initialize SwarmSearch.

        Args:
            config: Research configuration
            search_manager: Search manager instance
        """
        self.config = config or ResearchConfig.from_env()
        self.search_manager = search_manager or SearchManager()

        # Create the research graph
        self.graph = create_research_graph(self.config, self.search_manager)

    async def research(
        self,
        query: str,
        max_iterations: Optional[int] = None,
        verbose: bool = True
    ) -> ResearchState:
        """
        Execute research on a query.

        Args:
            query: Research query
            max_iterations: Override max iterations
            verbose: Print progress information

        Returns:
            Final research state
        """
        # Initialize state
        state = ResearchState(
            original_query=query,
            max_iterations=max_iterations or self.config.max_iterations
        )

        if verbose:
            print(f"\n{'='*60}")
            print(f"SwarmSearch Research Started")
            print(f"{'='*60}")
            print(f"Query: {query}")
            print(f"Max Iterations: {state.max_iterations}")
            print(f"{'='*60}\n")

        # Execute the graph
        with Timer("Total research time"):
            try:
                final_state = await self.graph.ainvoke(state)

                if verbose:
                    print(f"\n{'='*60}")
                    print(f"Research Completed")
                    print(f"{'='*60}")
                    print(f"Iterations: {final_state.iteration}")
                    print(f"Confidence: {final_state.confidence_score:.2f}")
                    print(f"Notes: {len(final_state.notes)}")
                    print(f"{'='*60}\n")

                return final_state

            except Exception as e:
                print(f"\nError during research: {e}")
                state.completed = True
                state.final_answer = f"Research failed with error: {str(e)}"
                return state

            finally:
                # Clean up
                await self.search_manager.close()

    async def close(self):
        """Clean up resources."""
        await self.search_manager.close()


async def main():
    """Main entry point."""
    import argparse

    parser = argparse.ArgumentParser(description="SwarmSearch - Deep Research System")
    parser.add_argument("query", help="Research query")
    parser.add_argument("-i", "--iterations", type=int, default=5, help="Max iterations")
    parser.add_argument("-o", "--output", help="Output file for results")
    parser.add_argument("-v", "--verbose", action="store_true", default=True, help="Verbose output")

    args = parser.parse_args()

    # Create SwarmSearch instance
    swarm = SwarmSearch()

    try:
        # Execute research
        result = await swarm.research(
            query=args.query,
            max_iterations=args.iterations,
            verbose=args.verbose
        )

        # Output results
        if args.output:
            with open(args.output, 'w', encoding='utf-8') as f:
                f.write(f"# SwarmSearch Research Results\n\n")
                f.write(f"**Query:** {result.original_query}\n\n")
                f.write(f"**Iterations:** {result.iteration}\n")
                f.write(f"**Confidence:** {result.confidence_score:.2f}\n\n")
                f.write(f"---\n\n")
                f.write(result.final_answer or "No answer generated.")
            print(f"\nResults saved to: {args.output}")
        else:
            print("\n" + "="*60)
            print("FINAL ANSWER")
            print("="*60)
            print(result.final_answer or "No answer generated.")
            print("="*60)

    except KeyboardInterrupt:
        print("\n\nResearch interrupted by user.")
    except Exception as e:
        print(f"\nError: {e}")
        raise
    finally:
        await swarm.close()


if __name__ == "__main__":
    asyncio.run(main())

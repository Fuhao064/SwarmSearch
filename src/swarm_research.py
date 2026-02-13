"""
SwarmSearch Swarm Research Module

This module provides a simple interface for conducting research using
the Swarm Agent pattern with multiple specialized AI agents.
"""

import asyncio
from typing import Dict, Any, Optional
from datetime import datetime

from .agents.master import MasterAgent
from .agents.specialists import (
    QueryAnalystAgent,
    SearchExecutorAgent,
    SourceValidatorAgent,
    InformationSynthesizerAgent,
    DeepResearcherAgent,
    ReportWriterAgent
)
from .agents.handoff import HandoffManager
from .agents.shared_memory import SharedMemory
from .orchestration.swarm_manager import SwarmManager
from .tools.search import SearchManager


class SwarmResearch:
    """
    Main interface for conducting research using the Swarm Agent pattern.

    Example:
        ```python
        from src.swarm_research import SwarmResearch

        swarm = SwarmResearch()

        results = await swarm.research(
            query="What are the latest advances in quantum computing?",
            verbose=True
        )

        print(results['report']['markdown'])
        ```
    """

    def __init__(self):
        """Initialize the SwarmResearch instance."""
        self.swarm = SwarmManager()
        self.search_manager = SearchManager()
        self._initialized = False

    async def _initialize(self):
        """Initialize all agents and register them with the swarm."""
        if self._initialized:
            return

        # Create agents
        agents = [
            MasterAgent(self.swarm.handoff_manager, self.swarm.shared_memory),
            QueryAnalystAgent(),
            SearchExecutorAgent(self.search_manager),
            SourceValidatorAgent(),
            InformationSynthesizerAgent(),
            DeepResearcherAgent(),
            ReportWriterAgent()
        ]

        # Register agents
        for agent in agents:
            self.swarm.register_agent(agent)

        self._initialized = True

    async def research(
        self,
        query: str,
        max_iterations: int = 15,
        verbose: bool = False
    ) -> Dict[str, Any]:
        """
        Conduct research using the swarm of agents.

        Args:
            query: The research question or topic
            max_iterations: Maximum number of agent handoffs (default: 15)
            verbose: Whether to print progress information (default: False)

        Returns:
            Dictionary containing:
            - status: 'completed' or 'failed'
            - query: The original research query
            - report: The final research report (if successful)
            - iterations: Number of agent handoffs performed
            - handoff_history: Sequence of agent transitions
            - error: Error message (if failed)
        """
        # Initialize swarm
        await self._initialize()

        if verbose:
            print(f"\n🔍 Starting Swarm Research: {query[:60]}...")
            print(f"   Max iterations: {max_iterations}")
            print(f"   Agents available: {len(self.swarm.agents)}\n")

        try:
            # Execute research
            results = await self.swarm.execute_research(
                query=query,
                starting_agent="MasterAgent",
                max_iterations=max_iterations,
                metadata={"verbose": verbose}
            )

            # Format response
            response = {
                "status": results.get("status", "unknown"),
                "query": query,
                "report": results.get("final_report", {}),
                "iterations": results.get("iterations", 0),
                "handoff_history": results.get("handoff_history", []),
                "session_id": results.get("session_id", "")
            }

            if results.get("status") == "failed":
                response["error"] = results.get("error", "Unknown error")

            if verbose:
                if response["status"] == "completed":
                    report = response["report"]
                    print(f"\n✅ Research completed successfully!")
                    print(f"   Iterations: {response['iterations']}")
                    print(f"   Word count: {report.get('word_count', 0):,}")
                    print(f"   Sections: {report.get('statistics', {}).get('sections_count', 0)}")
                else:
                    print(f"\n❌ Research failed: {response.get('error', 'Unknown error')}")

            return response

        except Exception as e:
            if verbose:
                print(f"\n❌ Research failed with exception: {e}")
                import traceback
                traceback.print_exc()

            return {
                "status": "failed",
                "query": query,
                "error": str(e),
                "report": {}
            }

        finally:
            # Clean up
            await self.search_manager.close()

    def get_swarm_status(self) -> Dict[str, Any]:
        """Get current status of the swarm."""
        return {
            "initialized": self._initialized,
            "registered_agents": len(self.swarm.agents) if self.swarm else 0,
            "agent_names": list(self.swarm.agents.keys()) if self.swarm else [],
            "metrics": self.swarm.get_metrics() if self.swarm else {}
        }


# Convenience function for synchronous usage
def research(
    query: str,
    max_iterations: int = 15,
    verbose: bool = False
) -> Dict[str, Any]:
    """
    Synchronous wrapper for conducting swarm research.

    Args:
        query: The research question or topic
        max_iterations: Maximum number of agent handoffs
        verbose: Whether to print progress information

    Returns:
        Dictionary containing research results
    """
    swarm = SwarmResearch()
    return asyncio.run(swarm.research(query, max_iterations, verbose))


# Example usage
if __name__ == "__main__":
    # Example: Run a research query
    query = "What are the latest advances in quantum computing in 2024?"

    print("=" * 80)
    print("SWARM SEARCH - Example Usage")
    print("=" * 80)
    print(f"\nQuery: {query}\n")

    # Run research
    results = research(query, max_iterations=10, verbose=True)

    # Print summary
    print("\n" + "=" * 80)
    print("RESULTS SUMMARY")
    print("=" * 80)
    print(f"Status: {results['status']}")
    print(f"Iterations: {results['iterations']}")

    if results['status'] == 'completed':
        report = results['report']
        print(f"\nReport Generated:")
        print(f"  Title: {report.get('title', 'N/A')}")
        print(f"  Word Count: {report.get('word_count', 0):,}")
        print(f"  Sections: {report.get('statistics', {}).get('sections_count', 0)}")

        # Save to file
        if report.get('markdown'):
            filename = f"research_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md"
            with open(filename, "w", encoding="utf-8") as f:
                f.write(report['markdown'])
            print(f"\n✓ Report saved to: {filename}")
    else:
        print(f"\n✗ Research failed: {results.get('error', 'Unknown error')}")

"""Example usage of the SwarmSearch Swarm Agent pattern."""

import asyncio
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Import swarm components
from src.agents.base import AgentContext, ResearchFinding
from src.agents.master import MasterAgent
from src.agents.specialists.query_analyst import QueryAnalystAgent
from src.agents.specialists.search_executor import SearchExecutorAgent
from src.agents.specialists.source_validator import SourceValidatorAgent
from src.agents.specialists.synthesizer import InformationSynthesizerAgent
from src.agents.specialists.deep_researcher import DeepResearcherAgent
from src.agents.specialists.report_writer import ReportWriterAgent
from src.agents.handoff import HandoffManager
from src.agents.shared_memory import SharedMemory
from src.orchestration.swarm_manager import SwarmManager
from src.tools.search import SearchManager


async def run_swarm_research(query: str, verbose: bool = True):
    """
    Run a research session using the swarm agent pattern.

    Args:
        query: The research query
        verbose: Whether to print detailed output

    Returns:
        Research results dictionary
    """
    if verbose:
        print("=" * 80)
        print("SWARM SEARCH - Multi-Agent Research System")
        print("=" * 80)
        print(f"\nResearch Query: {query}\n")
        print("Initializing swarm...\n")

    # Initialize components
    shared_memory = SharedMemory(namespace="research")
    handoff_manager = HandoffManager()
    search_manager = SearchManager()

    # Initialize swarm manager
    swarm = SwarmManager()
    swarm.shared_memory = shared_memory
    swarm.handoff_manager = handoff_manager

    # Create and register agents
    agents = {
        "MasterAgent": MasterAgent(handoff_manager, shared_memory),
        "QueryAnalystAgent": QueryAnalystAgent(),
        "SearchExecutorAgent": SearchExecutorAgent(search_manager),
        "SourceValidatorAgent": SourceValidatorAgent(),
        "InformationSynthesizerAgent": InformationSynthesizerAgent(),
        "DeepResearcherAgent": DeepResearcherAgent(),
        "ReportWriterAgent": ReportWriterAgent()
    }

    for name, agent in agents.items():
        swarm.register_agent(agent)
        if verbose:
            print(f"  ✓ Registered {name}")

    if verbose:
        print(f"\nTotal agents registered: {len(swarm.agents)}\n")
        print("Starting research execution...\n")
        print("-" * 80)

    try:
        # Execute research
        results = await swarm.execute_research(
            query=query,
            starting_agent="MasterAgent",
            max_iterations=15,
            metadata={"verbose": verbose}
        )

        if verbose:
            print("-" * 80)
            print("\nResearch session completed!\n")
            print(f"Status: {results.get('status', 'unknown')}")
            print(f"Iterations: {results.get('iterations', 0)}")

            if results.get('status') == 'completed':
                print("\n✓ Research completed successfully!")

                final_report = results.get('final_report', {})
                if final_report:
                    print(f"\nReport Statistics:")
                    print(f"  - Sections: {final_report.get('statistics', {}).get('sections_count', 0)}")
                    print(f"  - Word Count: {final_report.get('word_count', 0):,}")
                    print(f"  - Findings Included: {final_report.get('statistics', {}).get('total_findings', 0)}")

                    # Print first 500 chars of markdown
                    markdown = final_report.get('markdown', '')
                    if markdown and verbose:
                        print("\n" + "=" * 80)
                        print("REPORT PREVIEW (first 1000 characters):")
                        print("=" * 80)
                        print(markdown[:1000])
                        if len(markdown) > 1000:
                            print("\n... [Report continues - see full output] ...")
                        print("=" * 80)

            elif results.get('status') == 'failed':
                print(f"\n✗ Research failed: {results.get('error', 'Unknown error')}")

            # Print swarm metrics
            metrics = swarm.get_metrics()
            print("\n" + "=" * 80)
            print("SWARM METRICS:")
            print("=" * 80)
            print(f"  Registered Agents: {metrics['registered_agents']}")
            print(f"  Total Sessions: {metrics['total_research_sessions']}")
            print(f"  Successful: {metrics['successful_completions']}")
            print(f"  Failed: {metrics['failed_sessions']}")
            print(f"  Total Agent Executions: {metrics['total_agent_executions']}")

            # Print handoff history
            handoff_history = results.get('handoff_history', [])
            if handoff_history:
                print("\n" + "=" * 80)
                print("AGENT HANDOFF SEQUENCE:")
                print("=" * 80)
                for i, handoff in enumerate(handoff_history, 1):
                    status = "✓" if handoff.get('success') else "✗"
                    print(f"  {i}. {handoff.get('from_agent')} → {handoff.get('to_agent')} {status}")

        # Clean up
        await search_manager.close()

        return results

    except Exception as e:
        print(f"\n✗ Error during research: {e}")
        import traceback
        traceback.print_exc()

        # Clean up
        await search_manager.close()

        return {
            "status": "failed",
            "error": str(e),
            "query": query
        }


async def main():
    """Main entry point for example."""
    # Check for API keys
    if not os.getenv("OPENAI_API_KEY"):
        print("Warning: OPENAI_API_KEY not set. Some features may not work.")

    if not os.getenv("TAVILY_API_KEY") and not os.getenv("SERPER_API_KEY"):
        print("Warning: Neither TAVILY_API_KEY nor SERPER_API_KEY is set. Search functionality will be limited.")

    # Example queries
    queries = [
        "What are the latest advances in quantum computing in 2024?",
        # Add more queries here to test
    ]

    # Allow custom query from command line
    import sys
    if len(sys.argv) > 1:
        queries = [sys.argv[1]]

    for query in queries:
        results = await run_swarm_research(query, verbose=True)

        # Save report to file if successful
        if results.get("status") == "completed":
            final_report = results.get("final_report", {})
            if final_report and final_report.get("markdown"):
                filename = f"research_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md"
                with open(filename, "w", encoding="utf-8") as f:
                    f.write(final_report["markdown"])
                print(f"\n✓ Report saved to: {filename}")

        print("\n" + "=" * 80)
        print("Research session finished.")
        print("=" * 80 + "\n")


if __name__ == "__main__":
    asyncio.run(main())

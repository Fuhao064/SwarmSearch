"""
SwarmSearch Example Usage

This example demonstrates how to use SwarmSearch programmatically.
"""

import asyncio
import os
from src.models.state import ResearchState, ResearchConfig
from src.tools.search import SearchManager
from main import SwarmSearch


async def basic_example():
    """Basic usage example."""
    print("=" * 60)
    print("Basic SwarmSearch Example")
    print("=" * 60)

    # Create SwarmSearch instance with default configuration
    swarm = SwarmSearch()

    # Execute research
    result = await swarm.research(
        query="What are the main benefits and challenges of renewable energy adoption?",
        verbose=True
    )

    # Print results
    print("\n" + "=" * 60)
    print("RESEARCH RESULTS")
    print("=" * 60)
    print(f"\nFinal Answer:\n{result.final_answer}")
    print(f"\nConfidence Score: {result.confidence_score:.2f}")
    print(f"Iterations: {result.iteration}")
    print(f"Research Notes: {len(result.notes)}")
    print("=" * 60)

    await swarm.close()


async def custom_config_example():
    """Example with custom configuration."""
    print("\n" + "=" * 60)
    print("Custom Configuration Example")
    print("=" * 60)

    # Create custom configuration
    config = ResearchConfig(
        max_iterations=3,           # Fewer iterations
        max_subqueries=5,           # More sub-queries per iteration
        min_confidence_score=0.8,   # Higher confidence threshold
        enable_recursion=True,
        max_depth=2,
        llm_model="gpt-4o",         # Use more powerful model
        temperature=0.5             # Lower temperature for more focused output
    )

    # Create SwarmSearch with custom config
    swarm = SwarmSearch(config=config)

    # Execute research
    result = await swarm.research(
        query="How is artificial intelligence being used in climate change research?",
        verbose=True
    )

    # Print summary
    print("\n" + "=" * 60)
    print("CUSTOM CONFIG RESULTS SUMMARY")
    print("=" * 60)
    print(f"Query: {result.original_query}")
    print(f"Confidence: {result.confidence_score:.2f}")
    print(f"Iterations: {result.iteration}")
    print(f"Sub-queries: {len(result.sub_queries)}")
    print(f"\nAnswer Preview:\n{result.final_answer[:500]}...")
    print("=" * 60)

    await swarm.close()


async def streaming_example():
    """Example showing how to work with results programmatically."""
    print("\n" + "=" * 60)
    print("Programmatic Access Example")
    print("=" * 60)

    swarm = SwarmSearch()

    result = await swarm.research(
        query="What are the emerging trends in sustainable architecture?",
        verbose=False  # Silent mode
    )

    # Access all the research data programmatically
    print("\n📊 RESEARCH METADATA")
    print("-" * 40)
    print(f"Status: {'✓ Complete' if result.completed else '✗ Incomplete'}")
    print(f"Confidence: {result.confidence_score:.1%}")
    print(f"Iterations: {result.iteration}")
    print(f"Total sub-queries: {len(result.sub_queries)}")
    print(f"Research notes: {len(result.notes)}")

    print("\n📋 SUB-QUERIES BREAKDOWN")
    print("-" * 40)
    for i, sq in enumerate(result.sub_queries, 1):
        status = "✓" if sq.completed else "○"
        results_count = len(sq.results) if sq.results else 0
        print(f"{status} {i}. {sq.query}")
        print(f"   Purpose: {sq.purpose}")
        print(f"   Results: {results_count} sources\n")

    print("\n📝 RESEARCH NOTES SUMMARY")
    print("-" * 40)
    for i, note in enumerate(result.notes, 1):
        preview = note.content[:200].replace('\n', ' ')
        print(f"{i}. {note.topic}")
        print(f"   Confidence: {note.confidence:.1%}")
        print(f"   Preview: {preview}...\n")

    print("\n🔍 FINAL ANSWER")
    print("=" * 60)
    print(result.final_answer)
    print("=" * 60)

    await swarm.close()


async def main():
    """Run all examples."""
    print("\n" + "🐝 " * 20)
    print("SwarmSearch - Deep Research System Examples")
    print("🐝 " * 20 + "\n")

    # Run examples
    # Uncomment the examples you want to run

    # await basic_example()
    # await custom_config_example()
    # await streaming_example()

    # Or run all examples
    await basic_example()
    await custom_config_example()
    await streaming_example()

    print("\n" + "🐝 " * 20)
    print("All examples completed!")
    print("🐝 " * 20 + "\n")


if __name__ == "__main__":
    asyncio.run(main())

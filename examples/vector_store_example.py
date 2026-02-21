"""Example usage of vector store functionality."""

import asyncio
from src.swarm_research import SwarmResearch


async def example_basic_usage():
    """Basic example: Research and auto-save."""
    print("=" * 80)
    print("Example 1: Research with auto-save to vector store")
    print("=" * 80)

    swarm = SwarmResearch()

    # Research and auto-save
    result = await swarm.research_with_vector_store(
        query="What is quantum entanglement?",
        max_iterations=5,
        verbose=True,
        auto_save=True,
    )

    if result.get("status") == "completed":
        print(f"\n✓ Research completed and saved!")
        print(f"  Record ID: {result.get('record_id')}")


async def example_search_similar():
    """Example: Search similar research."""
    print("\n" + "=" * 80)
    print("Example 2: Search similar research")
    print("=" * 80)

    swarm = SwarmResearch()

    # Search for similar research
    similar = await swarm.search_similar_research(
        query="quantum physics",
        top_k=5,
    )

    if similar:
        print(f"\nFound {len(similar)} similar studies:\n")
        for i, study in enumerate(similar, 1):
            print(f"{i}. {study['report_title']}")
            print(f"   Score: {study['similarity_score']:.2f}")
            print(f"   Date: {study['created_at']}")
            print(f"   Summary: {study['report_summary'][:200]}...\n")
    else:
        print("\nNo similar studies found yet. Do some research first!")


async def example_list_records():
    """Example: List all research records."""
    print("\n" + "=" * 80)
    print("Example 3: List research records")
    print("=" * 80)

    swarm = SwarmResearch()

    records = await swarm.list_research_records(limit=20)

    if records:
        print(f"\nFound {len(records)} records:\n")
        for i, record in enumerate(records, 1):
            print(f"{i}. {record['report_title']}")
            print(f"   Query: {record['query']}")
            print(f"   Date: {record['created_at']}")
            print(f"   Words: {record['word_count']:,}\n")
    else:
        print("\nNo records found yet!")


if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1 and sys.argv[1] == "search":
        query = " ".join(sys.argv[2:]) if len(sys.argv) > 2 else "quantum physics"
        print(f"Searching for: {query}")
        asyncio.run(example_search_similar())
    elif len(sys.argv) > 1 and sys.argv[1] == "list":
        asyncio.run(example_list_records())
    else:
        asyncio.run(example_basic_usage())

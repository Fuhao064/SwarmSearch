"""
SwarmSearch Swarm Research Module

This module provides a simple interface for conducting research using
the Swarm Agent pattern with multiple specialized AI agents.
"""

import asyncio
from typing import Dict, Any, Optional, Callable, List
from datetime import datetime
from pathlib import Path

from .agents.master import MasterAgent
from .agents.specialists import (
    QueryAnalystAgent,
    SearchExecutorAgent,
    SourceValidatorAgent,
    InformationSynthesizerAgent,
    RedTeamAgent,
    DeepResearcherAgent,
    ReportWriterAgent
)
from .agents.handoff import HandoffManager
from .agents.shared_memory import SharedMemory
from .orchestration.swarm_manager import SwarmManager
from .tools.search import SearchManager
from .tools.crawler import CrawlerTool, CrawlerConfig
from .visualization import (
    ExecutionTracer,
    HTMLDashboardGenerator,
    VisualizationData
)
from config.settings import VectorStoreConfig
from .vector_store import (
    VectorStore,
    ChromaDBStore,
    ResearchRecord,
    VectorSearchResult,
    create_embedding_provider,
)


class SwarmResearch:
    """
    Main interface for conducting research using the Swarm Agent pattern.

    Example:
        ```python
        from src.swarm_research import SwarmResearch

        swarm = SwarmResearch()

        results = await swarm.research(
            query="What are the latest advances in quantum computing?",
            verbose=True,
            enable_visualization=True
        )

        print(results['report']['markdown'])
        ```
    """

    def __init__(self, crawler_config: Optional[Dict[str, Any]] = None, vector_store_config: Optional[VectorStoreConfig] = None):
        """
        Initialize the SwarmResearch instance.

        Args:
            crawler_config: Optional configuration for the web crawler
            vector_store_config: Optional configuration for the vector store
        """
        self.swarm = SwarmManager()
        self.search_manager = SearchManager()
        self.crawler = CrawlerTool(crawler_config or CrawlerConfig.default())
        self.vector_store_config = vector_store_config or VectorStoreConfig()
        self._vector_store: Optional[VectorStore] = None
        self._vector_store_initialized = False
        self._initialized = False
        self._tracer: Optional[ExecutionTracer] = None
        self._dashboard_generator: Optional[HTMLDashboardGenerator] = None

    async def _initialize(self):
        """Initialize all agents and register them with the swarm."""
        if self._initialized:
            return

        # Get crawl mode from config
        crawl_mode = self.crawler.config.get("search_mode", "auto")

        # Create agents
        agents = [
            MasterAgent(self.swarm.handoff_manager, self.swarm.shared_memory),
            QueryAnalystAgent(),
            SearchExecutorAgent(self.search_manager, self.crawler, crawl_mode),
            SourceValidatorAgent(),
            InformationSynthesizerAgent(),
            RedTeamAgent(),
            DeepResearcherAgent(self.crawler),
            ReportWriterAgent()
        ]

        # Register agents
        for agent in agents:
            self.swarm.register_agent(agent)

        self._initialized = True

    async def _initialize_vector_store(self):
        """Initialize the vector store if needed."""
        if self._vector_store_initialized:
            return

        self._vector_store = ChromaDBStore(config=self.vector_store_config)
        await self._vector_store.initialize()
        self._vector_store_initialized = True

    async def research(
        self,
        query: str,
        max_iterations: int = 15,
        verbose: bool = False,
        progress_callback: Optional[Callable[[Dict[str, Any]], None]] = None,
        enable_visualization: bool = False,
        visualization_output_dir: Optional[str] = None,
        enable_red_team: bool = True,
        metadata: Optional[Dict[str, Any]] = None,
        research_mode: str = "deep",
    ) -> Dict[str, Any]:
        """
        Conduct research using the swarm of agents.

        Args:
            query: The research question or topic
            max_iterations: Maximum number of agent handoffs (default: 15)
            verbose: Whether to print progress information (default: False)
            progress_callback: Optional callback for progress updates
            enable_visualization: Whether to enable visualization (default: False)
            visualization_output_dir: Directory to save visualization files (optional)
            enable_red_team: Whether to enable red team validation (default: True)
            metadata: Optional additional metadata to pass to agents (default: None)
            research_mode: "quick" for parallel search or "deep" for full pipeline (default: "deep")

        Returns:
            Dictionary containing:
            - status: 'completed' or 'failed'
            - query: The original research query
            - report: The final research report (if successful)
            - iterations: Number of agent handoffs performed
            - handoff_history: Sequence of agent transitions
            - visualization: Visualization data (if enabled)
            - visualization_files: Paths to visualization files (if saved)
            - error: Error message (if failed)
        """
        # Initialize swarm
        await self._initialize()

        if verbose:
            mode_label = "Quick Search" if research_mode == "quick" else "Deep Research"
            print(f"\n[>] Starting Swarm Research ({mode_label}): {query[:60]}...")
            print(f"   Max iterations: {max_iterations}")
            print(f"   Agents available: {len(self.swarm.agents)}")
            print(f"   Visualization: {'Enabled' if enable_visualization else 'Disabled'}")
            print(f"   Red Team: {'Enabled' if enable_red_team else 'Disabled'}\n")

        # Set up visualization tracer
        tracer: Optional[ExecutionTracer] = None
        combined_callback = progress_callback

        if enable_visualization:
            tracer = ExecutionTracer()
            self._tracer = tracer
            self._dashboard_generator = HTMLDashboardGenerator()

            # Combine callbacks
            async def wrapped_callback(event: Dict[str, Any]):
                await tracer.handle_event(event)
                if progress_callback:
                    if asyncio.iscoroutinefunction(progress_callback):
                        await progress_callback(event)
                    else:
                        progress_callback(event)

            combined_callback = wrapped_callback

        # Prepare base metadata
        exec_metadata = {
            "verbose": verbose,
            "progress_callback": combined_callback,
            "enable_red_team": enable_red_team,
        }
        
        # Merge with provided metadata
        if metadata:
            exec_metadata.update(metadata)

        try:
            # Execute research
            results = await self.swarm.execute_research(
                query=query,
                starting_agent="MasterAgent",
                max_iterations=max_iterations,
                metadata=exec_metadata,
                research_mode=research_mode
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

            # Add visualization data if enabled
            if enable_visualization and tracer:
                viz_data = tracer.get_data()
                viz_data.query = query
                response["visualization"] = viz_data.to_dict()

                # Save visualization files if output directory specified
                if visualization_output_dir:
                    saved_files = self._save_visualization_files(
                        viz_data,
                        visualization_output_dir,
                        response["session_id"]
                    )
                    response["visualization_files"] = {
                        k: str(v) for k, v in saved_files.items()
                    }

                    if verbose:
                        print(f"\n[*] Visualization files saved to: {visualization_output_dir}")
                        for name, path in saved_files.items():
                            print(f"   - {name}: {path.name}")

            if verbose:
                if response["status"] == "completed":
                    report = response["report"]
                    print(f"\n[OK] Research completed successfully!")
                    print(f"   Iterations: {response['iterations']}")
                    print(f"   Word count: {report.get('word_count', 0):,}")
                    print(f"   Sections: {report.get('statistics', {}).get('sections_count', 0)}")
                else:
                    print(f"\n[ERROR] Research failed: {response.get('error', 'Unknown error')}")

            return response

        except Exception as e:
            if verbose:
                print(f"\n[ERROR] Research failed with exception: {e}")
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
            await self.crawler.close()

    def _save_visualization_files(
        self,
        viz_data: VisualizationData,
        output_dir: str,
        session_id: str
    ) -> Dict[str, Path]:
        """
        Save visualization files to the specified directory.

        Args:
            viz_data: Visualization data
            output_dir: Output directory
            session_id: Session ID for filename prefix

        Returns:
            Dictionary of file type to Path
        """
        if not self._dashboard_generator:
            self._dashboard_generator = HTMLDashboardGenerator()

        prefix = session_id or datetime.now().strftime("%Y%m%d_%H%M%S")
        return self._dashboard_generator.save_all_files(
            viz_data,
            output_dir,
            prefix=prefix
        )

    def get_swarm_status(self) -> Dict[str, Any]:
        """Get current status of the swarm."""
        return {
            "initialized": self._initialized,
            "registered_agents": len(self.swarm.agents) if self.swarm else 0,
            "agent_names": list(self.swarm.agents.keys()) if self.swarm else [],
            "metrics": self.swarm.get_metrics() if self.swarm else {}
        }

    def get_last_visualization_data(self) -> Optional[VisualizationData]:
        """Get visualization data from the last research run."""
        if self._tracer:
            return self._tracer.get_data()
        return None

    async def research_with_vector_store(
        self,
        query: str,
        max_iterations: int = 15,
        verbose: bool = False,
        progress_callback: Optional[Callable[[Dict[str, Any]], None]] = None,
        enable_visualization: bool = False,
        visualization_output_dir: Optional[str] = None,
        auto_save: bool = True,
        search_similar_first: bool = False,
    ) -> Dict[str, Any]:
        """
        Conduct research and automatically save to vector store.

        Args:
            query: The research question or topic
            max_iterations: Maximum number of agent handoffs
            verbose: Whether to print progress information
            progress_callback: Optional progress callback
            enable_visualization: Whether to enable visualization
            visualization_output_dir: Directory to save visualization files
            auto_save: Whether to automatically save to vector store
            search_similar_first: Whether to search similar research first

        Returns:
            Dictionary containing research results and similar studies if requested
        """
        result = {
            "status": "failed",
            "query": query,
            "similar_research": [],
        }

        try:
            # Optionally search for similar research first
            if search_similar_first:
                try:
                    similar = await self.search_similar_research(query, top_k=3)
                    result["similar_research"] = similar
                    if verbose and similar:
                        print(f"\n📚 Found {len(similar)} similar research studies:")
                        for i, study in enumerate(similar, 1):
                            print(f"   {i}. {study['report_title']} (score: {study['similarity_score']:.2f})")
                except Exception as e:
                    if verbose:
                        print(f"   ⚠ Could not search similar research: {e}")

            # Conduct the research
            research_result = await self.research(
                query=query,
                max_iterations=max_iterations,
                verbose=verbose,
                progress_callback=progress_callback,
                enable_visualization=enable_visualization,
                visualization_output_dir=visualization_output_dir,
            )

            result.update(research_result)

            # Auto-save to vector store if successful
            if auto_save and research_result.get("status") == "completed":
                try:
                    await self._initialize_vector_store()
                    record = ResearchRecord.from_research_result(research_result)
                    record_id = await self._vector_store.add(record)
                    result["record_id"] = record_id
                    if verbose:
                        print(f"\n💾 Research saved to vector store (ID: {record_id})")
                except Exception as e:
                    if verbose:
                        print(f"\n⚠ Failed to save to vector store: {e}")
                    # Don't fail the whole research if save fails

            return result

        except Exception as e:
            result["error"] = str(e)
            return result

    async def search_similar_research(
        self,
        query: str,
        top_k: int = 5,
        similarity_threshold: Optional[float] = None,
    ) -> List[Dict[str, Any]]:
        """
        Search for similar research studies.

        Args:
            query: Search query
            top_k: Number of results to return
            similarity_threshold: Minimum similarity score (0-1)

        Returns:
            List of similar research results as dictionaries
        """
        await self._initialize_vector_store()

        results = await self._vector_store.search(
            query=query,
            top_k=top_k,
            similarity_threshold=similarity_threshold,
        )

        return [r.to_dict() for r in results]

    async def get_research_record(
        self,
        record_id: str,
    ) -> Optional[Dict[str, Any]]:
        """
        Get a specific research record by ID.

        Args:
            record_id: The record ID

        Returns:
            The research record as a dictionary, or None if not found
        """
        await self._initialize_vector_store()

        record = await self._vector_store.get(record_id)
        if record:
            return {
                "record_id": record.record_id,
                "query": record.query,
                "report_title": record.report_title,
                "report_markdown": record.report_markdown,
                "created_at": record.created_at.isoformat(),
                "completed_at": record.completed_at.isoformat() if record.completed_at else None,
                "session_id": record.session_id,
                "iterations": record.iterations,
                "word_count": record.word_count,
                "sections_count": record.sections_count,
                "confidence_score": record.confidence_score,
                "tags": record.tags,
            }
        return None

    async def list_research_records(
        self,
        limit: int = 100,
        offset: int = 0,
    ) -> List[Dict[str, Any]]:
        """
        List recent research records.

        Args:
            limit: Maximum number of records
            offset: Pagination offset

        Returns:
            List of research record summaries
        """
        await self._initialize_vector_store()

        records = await self._vector_store.list(limit=limit, offset=offset)

        return [
            {
                "record_id": r.record_id,
                "query": r.query,
                "report_title": r.report_title,
                "created_at": r.created_at.isoformat(),
                "word_count": r.word_count,
                "similarity_score": None,
            }
            for r in records
        ]

    async def delete_research_record(self, record_id: str) -> bool:
        """
        Delete a research record.

        Args:
            record_id: The record ID

        Returns:
            True if deleted
        """
        await self._initialize_vector_store()
        return await self._vector_store.delete(record_id)

    def get_vector_store(self) -> Optional[VectorStore]:
        """Get the underlying vector store instance."""
        return self._vector_store


# Convenience function for synchronous usage
def research(
    query: str,
    max_iterations: int = 15,
    verbose: bool = False,
    progress_callback: Optional[Callable[[Dict[str, Any]], None]] = None,
    enable_visualization: bool = False,
    visualization_output_dir: Optional[str] = None,
    research_mode: str = "deep",
) -> Dict[str, Any]:
    """
    Synchronous wrapper for conducting swarm research.

    Args:
        query: The research question or topic
        max_iterations: Maximum number of agent handoffs
        verbose: Whether to print progress information
        progress_callback: Optional callback for progress updates
        enable_visualization: Whether to enable visualization
        visualization_output_dir: Directory to save visualization files
        research_mode: "quick" for parallel search or "deep" for full pipeline

    Returns:
        Dictionary containing research results
    """
    swarm = SwarmResearch()
    return asyncio.run(swarm.research(
        query,
        max_iterations,
        verbose,
        progress_callback,
        enable_visualization,
        visualization_output_dir,
        research_mode=research_mode
    ))


# Example usage
if __name__ == "__main__":
    # Example: Run a research query with visualization
    query = "What are the latest advances in quantum computing in 2024?"

    print("=" * 80)
    print("SWARM SEARCH - Example Usage with Visualization")
    print("=" * 80)
    print(f"\nQuery: {query}\n")

    # Run research with visualization enabled
    import tempfile
    with tempfile.TemporaryDirectory() as tmpdir:
        results = research(
            query,
            max_iterations=10,
            verbose=True,
            enable_visualization=True,
            visualization_output_dir=tmpdir
        )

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

            if 'visualization_files' in results:
                print(f"\nVisualization Files:")
                for name, path in results['visualization_files'].items():
                    print(f"  - {name}: {path}")

            # Save to file
            if report.get('markdown'):
                filename = f"research_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md"
                with open(filename, "w", encoding="utf-8") as f:
                    f.write(report['markdown'])
                print(f"\n✓ Report saved to: {filename}")
        else:
            print(f"\n✗ Research failed: {results.get('error', 'Unknown error')}")

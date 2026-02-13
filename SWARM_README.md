# SwarmSearch Swarm Agent Pattern Implementation

This document describes the Swarm Agent Pattern implementation for SwarmSearch, which transforms the original LangGraph linear workflow into a multi-agent swarm system.

## Overview

The Swarm Agent Pattern enables SwarmSearch to operate as a coordinated group of specialized AI agents that collaborate on research tasks. Each agent has specific capabilities and can autonomously decide when to handoff tasks to other agents.

## Architecture

### Core Components

#### 1. Base Agent Framework (`src/agents/`)

- **`base.py`**: Defines `BaseAgent` class, `AgentContext`, `AgentResult`, and handoff structures
- **`handoff.py`**: `HandoffManager` for coordinating agent-to-agent transfers
- **`shared_memory.py`**: `SharedMemory` system for inter-agent communication
- **`context.py`**: `AgentContext` management and `ResearchFinding` data class
- **`master.py`**: `MasterAgent` - coordinates the entire swarm

#### 2. Specialist Agents (`src/agents/specialists/`)

| Agent | Purpose | Handoff Options |
|-------|---------|-----------------|
| `QueryAnalystAgent` | Analyzes queries, extracts concepts | SearchExecutor, DeepResearcher, Synthesizer |
| `SearchExecutorAgent` | Executes parallel searches | SourceValidator, Synthesizer, DeepResearcher |
| `SourceValidatorAgent` | Validates source credibility | Synthesizer, DeepResearcher, SearchExecutor |
| `InformationSynthesizerAgent` | Synthesizes findings | DeepResearcher, ReportWriter, SearchExecutor |
| `DeepResearcherAgent` | Performs recursive deep research | SearchExecutor, Synthesizer, ReportWriter |
| `ReportWriterAgent` | Generates final reports | MasterAgent |

#### 3. Orchestration Layer (`src/orchestration/`)

- **`swarm_manager.py`**: `SwarmManager` - manages the entire swarm lifecycle

### Data Flow

```
User Query
    ↓
MasterAgent (coordinates)
    ↓
QueryAnalystAgent (analyzes)
    ↓
SearchExecutorAgent (searches)
    ↓
SourceValidatorAgent (validates)
    ↓
InformationSynthesizerAgent (synthesizes)
    ↓
DeepResearcherAgent (deep dive - if needed)
    ↓
ReportWriterAgent (generates report)
    ↓
Final Report to User
```

### Handoff Mechanism

Agents can request handoffs to other agents via the `HandoffManager`:

```python
handoff_request = HandoffRequest(
    from_agent="SearchExecutorAgent",
    to_agent="SourceValidatorAgent",
    reason=HandoffReason.VALIDATION_NEEDED,
    reason_description="Validate search results",
    context_summary="Found 50 sources",
    deliverables={...},
    next_steps="Validate credibility"
)

result = await handoff_manager.request_handoff(handoff_request)
```

### Shared Memory

Agents communicate through a shared memory system:

```python
# Write to shared memory
await shared_memory.write(
    key="search_results",
    value=results,
    agent_name="SearchExecutorAgent"
)

# Read from shared memory
results = await shared_memory.read(
    key="search_results",
    agent_name="SourceValidatorAgent",
    default=[]
)
```

## Usage

### Basic Usage

```python
import asyncio
from src.orchestration.swarm_manager import SwarmManager
from src.tools.search import SearchManager

async def main():
    # Initialize swarm
    swarm = SwarmManager()

    # Create and register agents
    from src.agents.master import MasterAgent
    from src.agents.specialists import (
        QueryAnalystAgent,
        SearchExecutorAgent,
        SourceValidatorAgent,
        InformationSynthesizerAgent,
        DeepResearcherAgent,
        ReportWriterAgent
    )

    search_manager = SearchManager()

    agents = [
        MasterAgent(swarm.handoff_manager, swarm.shared_memory),
        QueryAnalystAgent(),
        SearchExecutorAgent(search_manager),
        SourceValidatorAgent(),
        InformationSynthesizerAgent(),
        DeepResearcherAgent(),
        ReportWriterAgent()
    ]

    for agent in agents:
        swarm.register_agent(agent)

    # Execute research
    results = await swarm.execute_research(
        query="What are the latest advances in quantum computing?",
        starting_agent="MasterAgent",
        max_iterations=15
    )

    # Print results
    if results["status"] == "completed":
        print("Research completed successfully!")
        print(f"Final report: {results.get('final_report', {})}")
    else:
        print(f"Research failed: {results.get('error', 'Unknown error')}")

    # Cleanup
    await search_manager.close()

if __name__ == "__main__":
    asyncio.run(main())
```

### Running the Example

```bash
# Set environment variables
export OPENAI_API_KEY="your-key"
export TAVILY_API_KEY="your-key"
# or
export SERPER_API_KEY="your-key"

# Run the example
python example_swarm.py "Your research question here"
```

## Architecture Comparison

### Before (LangGraph Linear)

```
Decompose → Search → Synthesize → Evaluate → [Finalize|Deep Dive]
     ↑___________________________________________|
```

- Fixed workflow
- State machine driven
- Hard to extend

### After (Swarm Agent Pattern)

```
                    ┌─────────────┐
              ┌────→│  Master     │←────┐
              │     │  Agent      │     │
              │     └──────┬──────┘     │
              │            │             │
         ┌────┴───┐   ┌────▼───┐   ┌────┴───┐
         │ Query  │   │ Search │   │ Report │
         │Analyst │   │Executor│   │ Writer│
         └────┬───┘   └────┬───┘   └────┬───┘
              │            │             │
         ┌────▼───┐   ┌────▼───┐         │
         │ Source │   │ Synthesizer      │
         │Validator│   │         │         │
         └────┬───┘   └────┬───┘         │
              │            │             │
              └────────────┴─────────────┘
```

- Dynamic workflow
- Agent-driven decisions
- Easy to extend with new agents
- Better fault isolation

## Future Enhancements

1. **Agent Learning**: Agents learn from past interactions
2. **Dynamic Agent Creation**: Create specialized agents on-the-fly
3. **Human-in-the-loop**: Allow human intervention at key decision points
4. **Distributed Swarm**: Run agents on multiple machines
5. **Visual Workflow**: Visualize agent interactions in real-time

## License

Same as SwarmSearch project.

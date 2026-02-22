# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

SwarmSearch is a multi-agent deep research system that uses a "swarm" (bee colony) pattern of specialized AI agents working together to conduct comprehensive research on any given topic. The system decomposes research queries, searches multiple information sources, validates credibility, synthesizes findings, and generates detailed reports.

## Architecture

**Key Pattern**: Multi-Agent System with sequential handoff coordination
- Agents work sequentially via a handoff mechanism
- Shared Memory for inter-agent communication (`src/agents/shared_memory.py`)
- Central Swarm Manager for orchestration (`src/orchestration/swarm_manager.py`)
- Master Agent coordinates specialist agents (`src/agents/master.py`)

### Agent Workflow

```
MasterAgent (creates 6-phase plan)
    ↓
QueryAnalystAgent (query decomposition)
    ↓
SearchExecutorAgent (web searches via Tavily/Serper/DuckDuckGo)
    ↓
SourceValidatorAgent (credibility validation)
    ↓
InformationSynthesizerAgent (findings integration)
    ↓
[DeepResearcherAgent] (optional, recursive deep research)
    ↓
ReportWriterAgent (final report generation)
```

### Key Components

| Component | File | Purpose |
|-----------|------|---------|
| **SwarmResearch** | `src/swarm_research.py` | Main public API interface |
| **SwarmManager** | `src/orchestration/swarm_manager.py` | Central orchestrator, manages agent lifecycle |
| **BaseAgent** | `src/agents/base.py` | Abstract base class for all agents |
| **HandoffManager** | `src/agents/handoff.py` | Manages agent-to-agent transfers |
| **SharedMemory** | `src/agents/shared_memory.py` | Async, thread-safe key-value store |
| **AgentContext** | `src/agents/context.py` | Context passed to agents during execution |
| **SearchManager** | `src/tools/search.py` | Search abstraction with fallback chain |

## Setup & Configuration

### Dependencies

```bash
pip install -r requirements.txt
```

Key dependencies:
- `langgraph>=0.2.0`, `langchain>=0.3.0` - Agent orchestration
- `tavily-python>=0.5.0` - Primary search API
- `aiohttp>=3.9.0` - Async HTTP
- `pydantic>=2.5.0` - Data validation
- `rich>=13.7.0` - TUI formatting

### Configuration Files

1. **`keys.json`** - API keys for LLM providers and search services
2. **`.env`** - Environment variables (LLM_MODEL, OPENAI_API_KEY, etc.)

Supported LLM providers: Alibaba (Qwen), Baidu (ERNIE), ZhipuAI (GLM), Google (Gemini), ByteDance (Doubao)

Search provider fallback chain: Tavily → Serper → DuckDuckGo

## How to Run

### Option 1: Interactive TUI (Recommended)

```bash
python app.py
```

Features:
- Menu-driven interface
- Model and parameter configuration
- Research history tracking
- Report preview and export (Markdown/HTML)

### Option 2: Command Line Interface

```bash
# Basic research
python cli.py "Your research question"

# With options
python cli.py "Your question" --provider alibaba --model qwen-flash --max-iterations 20 --verbose

# List available providers/models
python cli.py --list

# Interactive rich TUI mode
python cli.py --tui
```

### Option 3: Programmatic API

```python
from src.swarm_research import SwarmResearch

swarm = SwarmResearch()
results = await swarm.research(
    query="What are the latest advances in quantum computing?",
    max_iterations=15,
    verbose=True
)
print(results['report']['markdown'])
```

## Development Notes

### Entry Points

- **`app.py`** - Custom interactive TUI with ANSI colors
- **`cli.py`** - argparse + rich based CLI/TUI (more fully featured)
- **`src/swarm_research.py`** - Public API `SwarmResearch.research()`

### Key Data Flow

1. User query → `SwarmResearch.research()`
2. `SwarmManager.execute_research()` initializes context
3. `MasterAgent` creates 6-phase research plan
4. Agents hand off sequentially via `HandoffManager`
5. Each agent reads/writes from `SharedMemory`
6. `ReportWriterAgent` generates final report to shared memory
7. Result returned with Markdown, statistics, etc.

### Adding New Agents

1. Inherit from `BaseAgent` in `src/agents/base.py`
2. Implement `execute()` method
3. Override `should_handoff()` if needed
4. Register in `SwarmResearch._initialize()`
5. Update `MasterAgent` plan if needed

### Progress Callbacks

The system supports a `progress_callback` parameter that receives event dictionaries with timestamps. Events include:
- `session_started`, `session_completed`, `session_failed`
- `agent_started`, `agent_completed`
- `specialist_started`, `specialist_completed`, `specialist_timeout`
- `search_subquery_started`, `search_subquery_completed`
- `deep_research_started`, `deep_research_gap_started`, etc.

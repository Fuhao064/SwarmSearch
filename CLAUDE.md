# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

SwarmSearch is a multi-agent deep research system that uses a "swarm" pattern of specialized AI agents working together to conduct comprehensive research. The system decomposes research queries, searches multiple information sources, validates credibility, challenges findings with a red-team approach, synthesizes insights, and generates detailed reports with visualization.

## Architecture

**Key Pattern**: Multi-Agent System with sequential handoff coordination (Primary) and LangGraph workflow (Secondary/Experimental).

### Primary Workflow (SwarmManager)

The primary architecture uses a sequential handoff mechanism where a **MasterAgent** orchestrates specialist agents through a multi-phase research plan.

```
MasterAgent (7-phase orchestration)
    ↓
QueryAnalystAgent (query decomposition & entity extraction)
    ↓
SearchExecutorAgent (multi-source search via Tavily/Serper/DuckDuckGo)
    ↓
SourceValidatorAgent (credibility & fact-checking)
    ↓
InformationSynthesizerAgent (finding integration & pattern recognition)
    ↓
RedTeamAgent (challenges findings, detects biases, triggers deep dive)
    ↙           ↘
DeepResearcherAgent (optional)  ReportWriterAgent (final report generation)
```

### Key Components

| Component | File | Purpose |
|-----------|------|---------|
| **SwarmResearch** | `src/swarm_research.py` | Main public API and entry point |
| **SwarmManager** | `src/orchestration/swarm_manager.py` | Central orchestrator for the handoff-based swarm |
| **MasterAgent** | `src/agents/master.py` | Coordinates the 7-phase research execution plan |
| **RedTeamAgent** | `src/agents/specialists/red_team_agent.py` | Validates findings, detects cognitive biases, and challenges logic |
| **SharedMemory** | `src/agents/shared_memory.py` | Thread-safe, async key-value store for inter-agent communication |
| **ExecutionTracer** | `src/visualization/tracer.py` | Event-driven tracer that builds research paths and CoT |
| **ChromaDBStore** | `src/vector_store/chroma_store.py` | Vector database for storing and retrieving research history |
| **SearchManager** | `src/tools/search.py` | Search abstraction with multi-provider fallback chain |
| **ResearchGraph** | `src/graph/builder.py` | Alternative LangGraph-based implementation (in development) |

## Setup & Configuration

### Dependencies

```bash
pip install -r requirements.txt
```

Key dependencies:
- `langgraph>=0.2.0`, `langchain>=0.3.0` - Agent orchestration
- `chromadb>=0.5.0` - Vector storage
- `tavily-python>=0.5.0` - Primary search API
- `pydantic>=2.5.0` - Data validation
- `rich>=13.7.0` - TUI formatting

### Configuration Files

1. **`keys.json`** - API keys for LLM providers (OpenAI, Gemini, etc.) and search services.
2. **`.env`** - Environment variables (LLM_MODEL, OPENAI_API_KEY, SPECIALIST_TIMEOUT).

Supported LLM providers: Alibaba (Qwen), Baidu (ERNIE), ZhipuAI (GLM), Google (Gemini), ByteDance (Doubao), OpenAI.

Search provider fallback: Tavily → Serper → DuckDuckGo.

## How to Run

### Option 1: Interactive TUI

```bash
python app.py
```
Provides a full-featured menu for model selection, parameter tuning, and research history.

### Option 2: Command Line Interface

```bash
python cli.py "Research Topic" --provider google --model gemini-1.5-pro --max-iterations 20
```

### Option 3: Visualization Dashboard

When `enable_visualization=True` is used in `SwarmResearch.research()`, an interactive HTML dashboard is generated in the `reports/` directory, featuring:
- **Research Path Graph**: Visual representation of agent interactions and information flow.
- **Chain of Thought**: Sequential trace of reasoning steps across all agents.
- **Confidence Heatmap**: Visual mapping of evidence strength for key findings.

## Development Notes

### Data Flow

1. `SwarmResearch` initializes `SwarmManager` and `ExecutionTracer`.
2. `MasterAgent` creates a plan and delegates tasks via `HandoffManager`.
3. Specialists write findings to `SharedMemory` and emit progress events.
4. `ExecutionTracer` captures events to build visualization data.
5. `RedTeamAgent` evaluates the synthesis; if confidence is low or gaps exist, it may trigger `DeepResearcherAgent`.
6. `ReportWriterAgent` generates the final Markdown/HTML report.
7. Results are optionally persisted to `ChromaDBStore` for future retrieval.

### Adding New Agents

1. Inherit from `BaseAgent` in `src/agents/base.py`.
2. Register the agent in `src/swarm_research.py` (`_initialize` method).
3. If using the primary workflow, update the `MasterAgent` plan in `src/agents/master.py`.
4. If using LangGraph, add a new node and define edges in `src/graph/builder.py`.

# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

SwarmSearch is a multi-agent deep research system that uses a "swarm" pattern of specialized AI agents working together to conduct comprehensive research. The system decomposes research queries, searches multiple information sources, validates credibility, challenges findings with a red-team approach, synthesizes insights, and generates detailed reports with visualization.

## Common Commands

### Running the Application

```bash
# Interactive TUI (menu-driven interface)
python app.py

# CLI with query (non-interactive)
python cli.py "Your research query" --provider google --model gemini-2.5-flash --max-iterations 20

# List available providers and models
python cli.py --list

# CLI with language option
python cli.py --lang en "Your query"
```

### Testing

```bash
# Simple search test (no pytest required)
python test_simple.py
```

### Dependencies

```bash
pip install -r requirements.txt
```

## Configuration

### `keys.json` (API Keys)

Located at project root. Structure:
```json
{
  "providers": {
    "<provider_name>": {
      "base_url": "https://...",
      "api_key": "...",
      "models": {
        "<model_key>": "<model_name>"
      }
    }
  }
}
```

Supported providers: `alibaba` (Qwen), `baidu` (ERNIE), `zhipuai` (GLM), `google` (Gemini), `bytedance` (Doubao).

### `.env` (Environment Variables)

Key variables:
- `LLM_PROVIDER` / `LLM_MODEL_KEY` - Default LLM selection
- `OPENAI_API_BASE` - OpenAI-compatible endpoint URL
- `TAVILY_API_KEY` / `SERPER_API_KEY` - Search API keys (optional, Baidu/Sogou/DuckDuckGo work without keys)
- `SEARCH_TIMEOUT` - Search request timeout in seconds (default: 30)
- `SPECIALIST_TIMEOUT` - Agent execution timeout in seconds (default: 120)
- `SEARCH_PREFERRED_TOOL` - Preferred search engine: `baidu`/`sogou`/`tavily`/`serper`/`duckduckgo`
- `CRAWLER_HTTP_FALLBACK` - Fall back to HTTP when Playwright is unavailable (default: true)

## Architecture

### Primary Workflow (SwarmManager)

The system uses a sequential handoff mechanism where `MasterAgent` orchestrates specialist agents through a multi-phase research plan.

```
SwarmResearch.research()
  └─ SwarmManager.execute_research()
       └─ MasterAgent.execute() — 7-phase orchestration
            ├─ QueryAnalystAgent — query decomposition & entity extraction
            ├─ SearchExecutorAgent — multi-source search
            ├─ SourceValidatorAgent — credibility & fact-checking
            ├─ InformationSynthesizerAgent — finding integration
            ├─ RedTeamAgent — challenges findings, detects biases
            │    ├─ DeepResearcherAgent (optional, triggered by RedTeam)
            │    └─ ReportWriterAgent — final report generation
```

### Key Data Flow

1. `SwarmResearch` initializes `SwarmManager` and registers all agents.
2. `SwarmManager.execute_research()` creates an `AgentContext` and runs the agent loop.
3. Each agent executes via `agent.execute(context)`, returns `AgentResult`.
4. `agent.should_handoff()` determines the next agent; `HandoffManager` handles transition.
5. Agents write findings to `SharedMemory` (async key-value store).
6. `ExecutionTracer` captures progress events for visualization (optional).
7. `ReportWriterAgent` reads from `SharedMemory` and writes `final_report` key.
8. The final report is persisted to `ChromaDBStore` (optional vector store).

### Handoff Mechanism

The handoff flow in `SwarmManager`:
- Agent executes → returns `AgentResult` with `success: bool`
- `should_handoff()` returns `HandoffRequest` (from_agent, to_agent, reason)
- `HandoffManager.request_handoff()` validates and executes the transfer
- Context is updated via `context.record_handoff()`
- Loop continues with the new agent until `max_iterations` or no handoff requested

### Adding New Agents

1. Inherit from `BaseAgent` in `src/agents/base.py`.
2. Implement `execute(context) -> AgentResult`.
3. Optionally implement `should_handoff()` to direct workflow.
4. Register in `SwarmResearch._initialize()` (`src/swarm_research.py`).

### Search Provider Fallback

`SearchManager` tries providers in order: preferred tool → baidu → sogou → tavily → serper → duckduckgo. Falls back automatically when a provider returns no results.

### Windows Compatibility

The CLI (`cli.py` and `app.py`) forces UTF-8 stdout/stderr on Windows to avoid GBK encoding errors. The search module uses `socket.AF_INET` for DNS compatibility on Windows.

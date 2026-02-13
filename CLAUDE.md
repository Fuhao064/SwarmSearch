# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

SwarmSearch is a Deep Research system built with LangGraph that performs multi-step research workflows. It decomposes complex queries, searches multiple sources, synthesizes findings, and generates comprehensive answers with recursive depth exploration.

## Architecture

The system follows a LangGraph-based workflow architecture:

```
Decompose → Search → Synthesize → Evaluate → [Finalize|Deep Dive]
```

### Key Components

- **State Management** (`src/models/state.py`): Pydantic dataclasses define the `ResearchState` that flows through the graph. Key classes: `ResearchState`, `SubQuery`, `ResearchNote`, `ResearchConfig`.
- **Graph Builder** (`src/graph/builder.py`): `ResearchGraphBuilder` constructs the LangGraph workflow with conditional routing logic in `_get_next_step()`.
- **Nodes** (`src/nodes/`): Each node is a class implementing a workflow step:
  - `decomposer.py`: `QueryDecomposer` - Uses LLM to break queries into sub-queries
  - `searcher.py`: `SearchExecutor` - Executes searches via `SearchManager`
  - `synthesizer.py`: `Synthesizer` - Combines search results into research notes
  - `evaluator.py`: `Evaluator` - Determines continue/finalize/deep_dive decision
  - `finalizer.py`: `Finalizer` - Generates final markdown answer
- **Search Tools** (`src/tools/search.py`): `SearchManager` abstracts multiple search APIs (Tavily, Serper) with `BaseSearchTool` interface.
- **Configuration** (`config/settings.py`): Dataclass-based config with environment variable loading via `from_env()`.

## Common Commands

### Setup and Installation
```bash
# Create conda environment
conda create -n ALLinALL python=3.11
conda activate ALLinALL

# Install dependencies
pip install -r requirements.txt

# Install in editable mode
pip install -e .
```

### Environment Configuration
```bash
# Copy example env file and edit
cp .env.example .env
# Edit .env to add: OPENAI_API_KEY, TAVILY_API_KEY or SERPER_API_KEY
```

### Running the Application
```bash
# Basic CLI usage
python main.py "Your research question"

# With options
python main.py "Your research question" -i 3 -o results.md

# Run examples
python example.py
```

### Testing
```bash
# Run all tests
pytest

# Run specific test file
pytest tests/test_state.py

# Run with verbose output
pytest -v
```

### Code Quality
```bash
# Format with black
black src/ tests/

# Sort imports
isort src/ tests/

# Type checking
mypy src/
```

## Development Patterns

### Adding a New Node
1. Create class in `src/nodes/{node_name}.py` with `__init__(self, config)` and async `execute(state)` method
2. Import and instantiate in `ResearchGraphBuilder.__init__()`
3. Add node creation method `_create_{node}_node()`
4. Add routing logic in `_get_next_step()`
5. Add to conditional edges in `build()`

### Adding a New Search Provider
1. Create class in `src/tools/search.py` inheriting `BaseSearchTool`
2. Implement `async search(query, num_results)` returning `List[SearchResult]`
3. Add initialization in `SearchManager._init_tools()`

### State Modifications
The `ResearchState` dataclass uses `Annotated` with `operator.add` for append-only fields (`sub_queries`, `notes`). When updating state in nodes, return the modified state - LangGraph handles state updates.

## Important Notes

- The search manager requires at least one of `TAVILY_API_KEY` or `SERPER_API_KEY` to be set
- LLM calls default to OpenAI (requires `OPENAI_API_KEY`)
- The graph uses conditional routing - the `_get_next_step()` method determines the next node based on state
- Async/await pattern used throughout - all I/O operations (search, LLM calls) are async
- Research is iterative - the graph loops until confidence threshold is met or max iterations reached

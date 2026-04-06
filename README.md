# KingClaw

**Local-First, Task-Driven, Multi-Agent Intelligence System**

KingClaw is a modular agentic framework for deep research, web crawling, and knowledge synthesis. A central **Gateway** orchestrates a swarm of specialized agents through **dependency-based task scheduling**, **event sourcing**, and **strict tool permissions**.

It is designed to be:

- **Local-First** — you own the data and the runtime. No cloud APIs holding your session state.
- **Task-Driven** — every unit of work is a trackable `Task` with a full lifecycle, dependencies, retry budget, and priority.
- **Event-Sourced** — every action is an immutable `Event` appended to the session log.
- **Secure** — agents can only call tools they are explicitly granted. Violations are logged as security alerts.

---

## Architecture

KingClaw follows a **Hub-and-Spoke** model. The Gateway is the control plane; agents are stateless workers.

```
                         ┌──────────────────────┐
                         │     User Input        │
                         └──────────┬─────────────┘
                                    │
                         ┌──────────▼─────────────┐
                         │   KingClaw Gateway      │
                         │                         │
                         │  - Routing Table        │
                         │  - Task Scheduler       │
                         │  - Dependency Resolver  │
                         │  - Hook Registry        │
                         │  - Permission Enforcer  │
                         │  - Metrics Collector    │
                         └──┬──┬──┬──┬──┬──┬──────┘
                            │  │  │  │  │  │
              ┌─────────────┘  │  │  │  │  └──────────────┐
              │         ┌──────┘  │  │  └───────┐         │
              ▼         ▼         ▼  ▼          ▼         ▼
         ┌─────────┬─────────┬─────────┬─────────┬─────────┬─────────┐
         │ Planner │Discovery│ Crawler │Underst. │Reasoning│Synthesis│
         └─────────┴────┬────┴────┬────┴─────────┴────┬────┴─────────┘
                        │         │                    │
                   search tool  browser tool     MemoryStore
```

### The Gateway (Control Plane)

[`kingclaw/gateway/core.py`](kingclaw/gateway/core.py)

- **Task Scheduling** — tracks lifecycle: `PENDING` → `BLOCKED` → `IN_PROGRESS` → `COMPLETED` / `FAILED`
- **Dependency Resolution** — tasks with unmet dependencies are `BLOCKED` and auto-dispatched when all dependencies complete
- **Tool Permission Enforcement** — intercepts every `TOOL_CALLED` event and verifies the calling agent is authorized
- **Hook System** — pre/post hooks on tool execution and task dispatch (fail-open: a broken hook never blocks the pipeline)
- **Retry with Backoff** — failed tasks retry automatically with configurable exponential backoff
- **Metrics** — tracks tasks created/completed/failed, tool calls/errors/duration, knowledge items, retries
- **Completion Signaling** — `asyncio.Event`-based; no polling or sleep loops

### The Agent Swarm

[`kingclaw/agents/impl.py`](kingclaw/agents/impl.py)

All agents inherit from [`BaseAgent`](kingclaw/agents/base.py) and implement `handle_task()`.

| Agent | Role | Input | Output | Tools |
|:---|:---|:---|:---|:---|
| **Planner** | Strategist | User goal | Dependency chain of 5 tasks | — |
| **Discovery** | Scout | Topic/query | Candidate URLs | `search` |
| **Crawler** | Gatherer | List of URLs | Raw page content | `browser` |
| **Understanding** | Analyst | Raw content | Structured summaries | — |
| **Reasoning** | Judge | Structured data | Validated facts in MemoryStore | — |
| **Synthesis** | Writer | Validated facts | Final report with metrics | — |

### Memory & Knowledge

[`kingclaw/memory/store.py`](kingclaw/memory/store.py)

- **KnowledgeItem** — a discrete fact with source URL, confidence score, contradiction tracking, and supersession chain
- **Append-Only** — no in-place mutations; history is preserved
- **VectorStore** — keyword-based search stub, drop-in target for ChromaDB or FAISS

### Configuration

[`kingclaw/config.py`](kingclaw/config.py)

All configuration is through frozen dataclasses — immutable after creation.

| Config | Controls |
|:---|:---|
| `GatewayConfig` | Max concurrent tools, session timeout, hook toggle |
| `RetryConfig` | Max retries, base delay, exponential base, max delay |
| `ToolConfig` | Concurrency safety, per-tool timeout |
| `SessionConfig` | Search result count, max crawl URLs |

### Error Hierarchy

[`kingclaw/errors.py`](kingclaw/errors.py)

Every error carries a structured `context` dict for logging and debugging.

```
KingclawError
├── GatewayError
│   ├── SessionNotFoundError
│   └── AgentNotRegisteredError
├── ToolError
│   ├── ToolNotFoundError
│   ├── ToolPermissionError
│   └── ToolExecutionError
├── TaskError
│   ├── TaskDependencyError
│   └── MaxRetriesExceededError
├── AgentError
└── MemoryError
```

### Hook System

[`kingclaw/hooks.py`](kingclaw/hooks.py)

Hooks run at lifecycle phases: `PRE_TOOL`, `POST_TOOL`, `PRE_DISPATCH`, `POST_DISPATCH`, `ON_ERROR`, `ON_SESSION_COMPLETE`. They are priority-ordered and fail-open — a crashing hook is logged and skipped.

---

## Getting Started

### Prerequisites

- Python 3.11+
- `pydantic`

### Installation

```bash
git clone https://github.com/AMANSINGH1674/KingClaw.git
cd KingClaw
pip install pydantic
```

### Running a Session

```bash
python3 main.py
```

Default mission: *"Research the latest advancements in Solid State Batteries from 2024-2025"*

The pipeline:

1. **Planner** decomposes the goal into a dependency chain
2. **Discovery** searches for sources (tasks auto-dispatch as dependencies resolve)
3. **Crawler** fetches each URL
4. **Understanding** extracts structured summaries
5. **Reasoning** validates facts and stores them in the knowledge base
6. **Synthesis** compiles the final report with session metrics
7. Session trace saved to `session_log.json`

### Running Tests

```bash
pip install pytest pytest-asyncio pytest-cov
python3 -m pytest tests/ -v
```

Coverage report:

```bash
python3 -m pytest tests/ --cov=kingclaw --cov-report=term-missing
```

Current: **74 tests, 93% coverage**.

---

## Project Structure

```
KingClaw/
├── main.py                     # Entry point: bootstrap and execution
├── pytest.ini                  # Test configuration
├── kingclaw/
│   ├── __init__.py             # Public API exports
│   ├── types.py                # Pydantic models: Task, Event, Session, KnowledgeItem
│   ├── config.py               # Frozen dataclass configuration
│   ├── errors.py               # Custom error hierarchy with context
│   ├── hooks.py                # Pre/post hook registry (fail-open)
│   ├── agents/
│   │   ├── base.py             # BaseAgent contract and helpers
│   │   └── impl.py             # 6 core agent implementations
│   ├── gateway/
│   │   └── core.py             # Routing, scheduling, permissions, retry, metrics
│   ├── tools/
│   │   └── web.py              # Search and browser tools with metadata
│   └── memory/
│       └── store.py            # Append-only knowledge store with vector search
└── tests/
    ├── test_types.py           # 15 tests — models, enums, serialization
    ├── test_memory.py          # 13 tests — VectorStore, MemoryStore
    ├── test_gateway.py         # 18 tests — dispatch, permissions, retry, completion
    ├── test_hooks.py           #  5 tests — ordering, fail-open, context merging
    ├── test_errors.py          #  9 tests — hierarchy, context propagation
    ├── test_config.py          #  6 tests — defaults, immutability
    ├── test_tools.py           #  5 tests — search, browser, metadata
    └── test_integration.py     #  3 tests — full pipeline E2E
```

---

## Task Lifecycle

```
PENDING ──► BLOCKED ──► IN_PROGRESS ──► COMPLETED
                │               │
                │               └──► FAILED ──► (retry) ──► IN_PROGRESS
                │                       │
                │                       └──► (max retries) ──► FAILED (terminal)
                │
                └──► CANCELLED
```

- **PENDING** — created, no unmet dependencies, waiting for dispatch
- **BLOCKED** — dependencies not yet complete; auto-dispatched when they resolve
- **IN_PROGRESS** — assigned agent is executing
- **COMPLETED** — agent reported success; triggers `_check_unblocked_tasks()`
- **FAILED** — error occurred; retried up to `max_retries` with exponential backoff
- **CANCELLED** — manually or programmatically cancelled

---

## Developer Guide

### Adding a New Agent

1. Inherit from `BaseAgent` in [`kingclaw/agents/base.py`](kingclaw/agents/base.py)
2. Implement `async handle_task(self, session, task)`
3. Use helpers: `emit_tool_call()`, `emit_subtask()`, `complete_task()`, `fail_task()`
4. Register in `main.py` via `gateway.register_agent(agent, allowed_tools=[...])`

### Adding a Tool

1. Create an async function in `kingclaw/tools/`
2. Add it to `TOOL_METADATA` with concurrency and timeout settings
3. Register in `main.py` — tools from `TOOL_METADATA` are auto-registered
4. Grant permission to specific agents via `allowed_tools`

### Adding a Hook

```python
from kingclaw.hooks import Hook, HookPhase

async def log_tool_call(session, ctx):
    print(f"Tool called: {ctx.get('tool_call')}")
    return None  # or return dict to merge into context

gateway.hooks.register(
    Hook(phase=HookPhase.PRE_TOOL, name="log_calls", fn=log_tool_call, priority=0)
)
```

### Connecting Real LLMs

The agents in `impl.py` use `mock_llm_call()`. To make this real:

1. Install `anthropic` or `openai` SDK
2. Replace mock logic in `PlannerAgent`, `UnderstandingAgent`, `SynthesisAgent` with API calls
3. Use `task.description` as the prompt and parse the response into the expected output

### Connecting Real Tools

- **Search**: Replace `search_tool` with SerpAPI, Brave Search, or Tavily
- **Browser**: Replace `browser_tool` with Playwright (`pip install playwright`)
- **Vector DB**: Swap `VectorStore` for ChromaDB or FAISS — the interface is `add()` and `search()`

---

## Roadmap

- [x] Task-driven architecture with dependency resolution
- [x] Gateway orchestration with routing table and scheduling
- [x] Event sourcing and session logs
- [x] Tool permission enforcement
- [x] Hook system (pre/post lifecycle phases)
- [x] Retry with exponential backoff
- [x] Session metrics and completion signaling
- [x] Custom error hierarchy
- [x] Frozen configuration dataclasses
- [x] Test suite (74 tests, 93% coverage)
- [ ] LLM integration (Anthropic / OpenAI / Ollama)
- [ ] Real browser via Playwright
- [ ] Vector DB (ChromaDB or FAISS)
- [ ] FastAPI layer for frontend integration
- [ ] Human-in-the-loop (Gateway pauses for user clarification)
- [ ] Concurrent tool execution (parallel dispatch for concurrent-safe tools)
- [ ] Persistent session storage (SQLite / PostgreSQL)

---

*Built by the KingClaw Team.*

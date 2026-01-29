# KingClaw 🦀👑

**A Local-First, Task-Driven, Multi-Agent Intelligence System**

> "Not just a scraper. Not just a chatbot. A persistent intelligence system."

KingClaw is a production-grade, modular, agentic framework designed to perform deep research, web crawling, and knowledge synthesis. Unlike traditional monolithic bots, KingClaw uses a **Gateway Architecture** to orchestrate a swarm of specialized agents via **Task-Based Execution**.

It is designed to be:
*   **Local-First**: You own the data and the runtime.
*   **Task-Driven**: Everything is a trackable task with a lifecycle.
*   **Event-Sourced**: Every action is an observable structured event.
*   **Secure**: Agents have strict permissions and cannot execute unauthorized tools.

---

## 📖 Table of Contents

- [Core Philosophy](#-core-philosophy)
- [Architecture](#-architecture)
  - [The Gateway (Control Plane)](#1-the-gateway-control-plane)
  - [The Agent Swarm](#2-the-agent-swarm)
  - [Memory & Knowledge](#3-memory--knowledge)
- [Getting Started](#-getting-started)
- [Project Structure](#-project-structure)
- [Detailed Component Guide](#-detailed-component-guide)
- [Developer Guide](#-developer-guide)
- [Roadmap](#-roadmap)

---

## 🧠 Core Philosophy

1.  **Local-First Execution**: You control the machine, the data, and the agents. No black-box cloud APIs holding your session state.
2.  **Gateway-Orchestrated**: Intelligence is decoupled from orchestration. A "dumb" Gateway routes tasks and events between "smart" Agents based on a routing table.
3.  **Task-Driven Agency**: Agents don't just "chat". They accept assigned `Tasks`, perform work, and report `Results`.
4.  **Tool-Driven**: Agents interact with the world strictly via registered Tools (e.g., `browser`, `search`). Permissions are enforced by the Gateway.
5.  **Observable Loops**: Every decision, tool call, and state change is emitted as a structured `Event` (e.g., `TASK_CREATED`, `TOOL_CALLED`, `KNOWLEDGE_ADDED`).
6.  **Append-Only Knowledge**: Facts are stored in an immutable log, preserving the history of what was known and when.

---

## 🏗 Architecture

KingClaw follows a **Hub-and-Spoke** model managed by the Gateway.

```mermaid
graph TD
    User[User Input] --> Gateway
    
    subgraph "Control Plane"
        Gateway[KingClaw Gateway]
        Router[Routing Table]
    end
    
    subgraph "Agent Swarm"
        Gateway <-->|Task/Event| Planner[Planner Agent]
        Gateway <-->|Task/Event| Discovery[Discovery Agent]
        Gateway <-->|Task/Event| Crawler[Crawler Agent]
        Gateway <-->|Task/Event| Understanding[Understanding Agent]
        Gateway <-->|Task/Event| Reasoning[Reasoning Agent]
        Gateway <-->|Task/Event| Synthesis[Synthesis Agent]
    end
    
    subgraph "Infrastructure"
        Discovery -.-> SearchTool
        Crawler -.-> BrowserTool
        Reasoning -.-> MemoryStore
    end
```

### 1. The Gateway (Control Plane)
Located at [`kingclaw/gateway/core.py`](kingclaw/gateway/core.py).
*   **Role**: The central nervous system.
*   **Responsibility**: 
    *   **Task Scheduling**: Tracks lifecycle (`PENDING` -> `IN_PROGRESS` -> `COMPLETED`).
    *   **Routing**: Dispatches tasks to agents based on `RoutingTable`.
    *   **Security**: Intercepts `TOOL_CALLED` events and verifies permissions.
    *   **Observability**: Aggregates all events into a session log.

### 2. The Agent Swarm
Located at [`kingclaw/agents/impl.py`](kingclaw/agents/impl.py).
Agents are specialized workers implementing a strict contract.

| Agent | Role | Input | Output | Tools |
| :--- | :--- | :--- | :--- | :--- |
| **Planner** | Strategist | User Goal | Task Dependency Chain | LLM |
| **Discovery** | Scout | Topic/Query | Candidate URLs | `search` |
| **Crawler** | Gatherer | List of URLs | Raw Content | `browser` |
| **Understanding** | Analyst | Raw Content | Structured Entities | LLM |
| **Reasoning** | Judge | Structured Data | Validated Facts | Memory Store |
| **Synthesis** | Writer | Validated Facts | Final Report | LLM |

### 3. Memory & Knowledge
Located at [`kingclaw/memory/store.py`](kingclaw/memory/store.py).
*   **KnowledgeItem**: A discrete, validated fact with a source URL and confidence score.
*   **Append-Only Log**: No in-place mutations. History is preserved.
*   **Vector Store**: Semantic search capability to recall relevant facts (currently a keyword-based stub, extensible to Chroma/FAISS).

---

## 🚀 Getting Started

### Prerequisites
*   Python 3.8+
*   `pydantic`

### Installation

```bash
# Clone the repository
git clone https://github.com/AMANSINGH1674/KingClaw.git
cd KingClaw

# Install dependencies
pip install pydantic
```

### Running a Session

The entry point is [`main.py`](main.py), which sets up the Gateway, registers agents, and launches a sample mission.

```bash
python3 main.py
```

By default, it runs a research mission: *"Research the latest advancements in Solid State Batteries from 2024-2025"*.

It will:
1.  **Plan** the research tasks.
2.  **Discover** sources using the search tool.
3.  **Crawl** the found URLs.
4.  **Understand** and extract information.
5.  **Validate** facts against memory.
6.  **Synthesize** a final report.
7.  **Save** the entire session trace to `session_log.json`.

---

## 📂 Project Structure

```text
KingClaw/
├── main.py                 # Entry point: bootstrapping and execution
├── session_log.json        # Output: Structured log of the last run
├── kingclaw/
│   ├── types.py            # Core Pydantic models (Task, Event, KnowledgeItem)
│   ├── agents/
│   │   ├── base.py         # BaseAgent contract & helper methods
│   │   └── impl.py         # Implementation of the 6 Core Agents
│   ├── gateway/
│   │   └── core.py         # Routing Table, Task Scheduler, Event Bus
│   ├── tools/
│   │   └── web.py          # Tools: Search, Browser (Async)
│   └── memory/
│       └── store.py        # Append-Only Knowledge Store & Vector Interface
```

---

## 📘 Detailed Component Guide

### Task Lifecycle
Tasks flow through defined states in [`kingclaw/types.py`](kingclaw/types.py):
1.  `PENDING`: Created by Planner or User.
2.  `IN_PROGRESS`: Assigned to an Agent.
3.  `COMPLETED`: Agent successfully finished.
4.  `FAILED`: Error occurred (retries handled by Gateway).

### The Event Loop
1.  **Planner** emits `TASK_CREATED` events (e.g., "Find sources", "Crawl sources").
2.  **Gateway** adds them to the schedule.
3.  **Gateway** picks a pending task and dispatches it to the assigned Agent.
4.  **Agent** handles the task:
    *   May emit `TOOL_CALLED` -> Gateway executes tool -> returns `TOOL_RESULT`.
    *   May emit `KNOWLEDGE_ADDED` -> stored in Memory.
    *   Finally emits `TASK_UPDATED` (status=`COMPLETED`).
5.  **Gateway** checks dependencies and triggers the next task.

### Observability
All actions are recorded. You can inspect `session_log.json` to see exactly what happened:
```json
{
  "events": [
    {
      "type": "task_created",
      "content": "Research batteries...",
      "source": "user"
    },
    {
      "type": "tool_called",
      "content": { "tool": "search", "args": { "query": "..." } },
      "source": "discovery"
    }
  ]
}
```

---

## 🛠 Developer Guide

### Adding a New Agent
1.  Inherit from `BaseAgent` in `kingclaw/agents/base.py`.
2.  Implement `handle_task(task, context)`.
3.  Register it in `main.py` via `gateway.register_agent()`.
4.  Add it to the `RoutingTable` in `kingclaw/gateway/core.py`.

### Adding a Tool
1.  Create an async function in `kingclaw/tools/`.
2.  Register it in `main.py` via `gateway.register_tool("name", func)`.
3.  Grant permission to specific agents via `allowed_tools=["name"]`.

### Connecting Real LLMs
Currently, `kingclaw/agents/impl.py` uses mock logic. To make this "real":
1.  Install `openai` or `anthropic` SDK.
2.  In `PlannerAgent`, `UnderstandingAgent`, `SynthesisAgent`:
    *   Replace the mock logic with an API call.
    *   Use the `Task` description as the prompt.
    *   Parse the LLM response into the expected output format.

---

## 🗺 Roadmap

- [x] **Task-Driven Architecture**: Fully implemented.
- [x] **Gateway Orchestration**: Routing table and task scheduling.
- [x] **Structured Observability**: Event sourcing and session logs.
- [ ] **LLM Integration**: Connect to OpenAI/Ollama.
- [ ] **Real Browser**: Replace stubbed `browser_tool` with `playwright`.
- [ ] **Vector DB**: Replace in-memory list with ChromaDB or FAISS.
- [ ] **API Layer**: Wrap `Gateway` in FastAPI for a React/Next.js frontend.
- [ ] **Human-in-the-Loop**: Allow the Gateway to pause and ask the User for clarification during execution.

---

*Built with 🦀 by the KingClaw Team.*

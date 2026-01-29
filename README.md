# KingClaw 🦀👑

**A Local-First, Autonomous Intelligence & Web Crawling Agent**

> "Not just a scraper. Not just a chatbot. A persistent intelligence system."

KingClaw is a modular, agentic framework designed to perform deep research, web crawling, and knowledge synthesis. Unlike traditional monolithic bots, KingClaw uses a **Gateway Architecture** to orchestrate a swarm of specialized agents—each with distinct roles, tools, and permissions.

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
- [Comparison to Moltbot](#-comparison-to-moltbot)
- [Roadmap](#-roadmap)

---

## 🧠 Core Philosophy

1.  **Local-First Execution**: You control the machine, the data, and the agents. No black-box cloud APIs holding your session state.
2.  **Gateway-Style Control Plane**: Intelligence is decoupled from orchestration. A "dumb" Gateway routes messages between "smart" Agents.
3.  **Tool-Driven Agency**: Agents do not hallucinate actions; they must call explicit, permission-scoped tools (e.g., `browser`, `search`, `database`).
4.  **Observable Loops**: Every decision, plan, and tool output is an inspectable message event.
5.  **Validated Knowledge**: The goal isn't just "chat"—it's building a structured repository of facts validated against multiple sources.

---

## 🏗 Architecture

KingClaw follows a **Hub-and-Spoke** model managed by the Gateway.

```mermaid
graph TD
    User[User Input] --> Gateway
    
    subgraph "Control Plane"
        Gateway[KingClaw Gateway]
    end
    
    subgraph "Agent Swarm"
        Gateway <-->|Task/Plan| Planner[Planner Agent]
        Gateway <-->|Query/URLs| Discovery[Discovery Agent]
        Gateway <-->|Fetch/HTML| Crawler[Crawler Agent]
        Gateway <-->|Raw/Entities| Understanding[Understanding Agent]
        Gateway <-->|Facts/Validation| Reasoning[Reasoning Agent]
        Gateway <-->|Draft/Report| Synthesis[Synthesis Agent]
    end
    
    subgraph "Infrastructure"
        Discovery -.-> SearchTool
        Crawler -.-> BrowserTool
        Reasoning -.-> MemoryStore
    end
```

### 1. The Gateway (Control Plane)
Located at [`kingclaw/gateway/core.py`](kingclaw/gateway/core.py).
*   **Role**: Traffic controller.
*   **Responsibility**: Manages Sessions, routes messages (e.g., `RESULT` from Discovery -> `CRAWL` task for Crawler), and handles error propagation.
*   **Intelligence**: None. It follows strict routing rules.

### 2. The Agent Swarm
Located at [`kingclaw/agents/impl.py`](kingclaw/agents/impl.py).
Agents are specialized workers. They do not talk to each other directly; they talk to the Gateway.

| Agent | Role | Input | Output | Tools |
| :--- | :--- | :--- | :--- | :--- |
| **Planner** | Strategist | User Goal | Execution Plan | LLM |
| **Discovery** | Scout | Topic/Query | List of Candidate URLs | `SearchTool` |
| **Crawler** | Gatherer | List of URLs | Raw HTML/Content | `BrowserTool` |
| **Understanding** | Analyst | Raw HTML | Structured Entities/Summary | LLM |
| **Reasoning** | Judge | Structured Data | Validated Facts (with Confidence) | Memory Store |
| **Synthesis** | Writer | Validated Facts | Final Report | LLM |

### 3. Memory & Knowledge
Located at [`kingclaw/memory/store.py`](kingclaw/memory/store.py).
*   **KnowledgeItem**: A discrete, validated fact with a source URL and confidence score.
*   **Vector Store** (Stubbed): Semantic search capability to recall relevant facts during reasoning.

---

## 🚀 Getting Started

### Prerequisites
*   Python 3.8+
*   `pydantic`

### Installation

```bash
# Clone the repository
git clone https://github.com/yourusername/kingclaw.git
cd kingclaw

# Install dependencies
pip install pydantic
```

### Running a Session

The entry point is [`main.py`](main.py), which sets up the Gateway, registers agents, and launches a sample mission.

```bash
python3 main.py
```

By default, it runs a research mission: *"Research the architecture of autonomous AI agents."*

---

## 📂 Project Structure

```text
KingClaw/
├── main.py                 # Entry point: bootstrapping and execution
├── kingclaw/
│   ├── types.py            # Core Pydantic models (Message, Session, AgentRole)
│   ├── agents/
│   │   ├── base.py         # BaseAgent class (tool registry, logging)
│   │   └── impl.py         # Implementation of the 6 Core Agents
│   ├── gateway/
│   │   └── core.py         # The Event Bus & Router
│   ├── tools/
│   │   └── web.py          # Tools: Search, Browser (Playwright/HTTP)
│   └── memory/
│       └── store.py        # Knowledge Store & Vector DB stub
```

---

## 📘 Detailed Component Guide

### Message Protocol
Communication happens via strict typed messages defined in [`kingclaw/types.py`](kingclaw/types.py).
*   **Roles**: `planner`, `discovery`, `crawler`, etc.
*   **Types**: `task`, `result`, `error`, `plan`, `knowledge`.

### The Agent Loop
1.  **User** sends a `TASK`.
2.  **Gateway** routes to **Planner**.
3.  **Planner** emits a `PLAN`.
4.  **Gateway** sees a `PLAN`, activates **Discovery**.
5.  **Discovery** uses `SearchTool`, returns URLs (`RESULT`).
6.  **Gateway** routes URLs to **Crawler**.
7.  **Crawler** fetches pages, returns Content (`RESULT`).
8.  **Gateway** routes Content to **Understanding**.
9.  **Understanding** extracts Entities (`RESULT`).
10. **Gateway** routes Entities to **Reasoning**.
11. **Reasoning** validates against **Memory**, emits Facts (`RESULT`).
12. **Gateway** routes Facts to **Synthesis**.
13. **Synthesis** compiles the Final Report.

---

## 🛠 Developer Guide

### Adding a New Agent
1.  Inherit from `BaseAgent` in `kingclaw/agents/base.py`.
2.  Implement `process(message, session)`.
3.  Register it in `main.py` via `gateway.register_agent()`.
4.  Add routing logic in `KingclawGateway.dispatch()`.

### Adding a Tool
1.  Create a class in `kingclaw/tools/`.
2.  In your Agent's `__init__`, call `self.register_tool("name", tool_instance.method)`.
3.  In `process()`, call `await self.execute_tool("name", **kwargs)`.

### Connecting Real LLMs
Currently, `kingclaw/agents/impl.py` uses a `mock_llm_call` function. To make this "real":
1.  Install `openai` or `anthropic` SDK.
2.  Replace `mock_llm_call` with an API call to GPT-4 or Claude 3.5 Sonnet.
3.  Inject system prompts specific to each Agent Role (e.g., "You are a Planner...").

---

## 🆚 Comparison to Moltbot

KingClaw is a spiritual successor and architectural evolution of the `moltbot-main` codebase.

| Feature | Moltbot (Reference) | KingClaw (This Project) |
| :--- | :--- | :--- |
| **Architecture** | Monolithic Dispatcher Loop | Distributed Gateway + Agent Swarm |
| **State** | Chat Session History | Structured Knowledge Store |
| **Agent Identity** | Single Generalist Bot | Team of Specialized Experts |
| **Language** | TypeScript | Python (Data/AI Ecosystem) |
| **Focus** | ChatOps & Automation | Deep Research & Fact Synthesis |

---

## 🗺 Roadmap

- [ ] **LLM Integration**: Connect `mock_llm_call` to OpenAI/Ollama.
- [ ] **Real Browser**: Replace stubbed `SimpleBrowserTool` with `playwright`.
- [ ] **Vector DB**: Replace in-memory list with ChromaDB or FAISS.
- [ ] **API Layer**: Wrap `Gateway` in FastAPI for a React/Next.js frontend.
- [ ] **Human-in-the-Loop**: Allow the Gateway to pause and ask the User for clarification during execution.

---

*Built with 🦀 by the KingClaw Team.*

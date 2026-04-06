"""Implementation of the 6 core KingClaw agents."""

from __future__ import annotations

import logging
from typing import Any

from kingclaw.agents.base import BaseAgent
from kingclaw.memory.store import MemoryStore
from kingclaw.types import (
    AgentRole,
    KnowledgeItem,
    Session,
    Task,
    TaskStatus,
    ToolCall,
    ToolResult,
)

logger = logging.getLogger(__name__)


def mock_llm_call(prompt: str, role: str) -> str:
    """Simulates an LLM response. Replace with real API calls."""
    if role == "planner":
        return "Plan: 1. Discovery 2. Crawl 3. Understand 4. Reason 5. Synthesize"
    return f"Processed by {role}: {prompt[:80]}..."


class PlannerAgent(BaseAgent):
    def __init__(self) -> None:
        super().__init__(role=AgentRole.PLANNER, name="Planner")

    async def handle_task(self, session: Session, task: Task) -> None:
        self.log(f"Planning for goal: {task.description}")

        # Build the full dependency chain upfront
        discovery_task = Task(
            description=f"Find sources for: {session.user_goal}",
            assigned_to=AgentRole.DISCOVERY,
            dependencies=[task.id],
        )
        await self.emit_subtask(session.id, discovery_task)

        crawl_task = Task(
            description="Crawl found sources",
            assigned_to=AgentRole.CRAWLER,
            dependencies=[discovery_task.id],
        )
        await self.emit_subtask(session.id, crawl_task)

        understand_task = Task(
            description="Extract entities and summary",
            assigned_to=AgentRole.UNDERSTANDING,
            dependencies=[crawl_task.id],
        )
        await self.emit_subtask(session.id, understand_task)

        reason_task = Task(
            description="Validate facts",
            assigned_to=AgentRole.REASONING,
            dependencies=[understand_task.id],
        )
        await self.emit_subtask(session.id, reason_task)

        synthesis_task = Task(
            description="Generate final report",
            assigned_to=AgentRole.SYNTHESIS,
            dependencies=[reason_task.id],
        )
        await self.emit_subtask(session.id, synthesis_task)

        await self.complete_task(session.id, task.id, "Plan created with 5 steps.")


class DiscoveryAgent(BaseAgent):
    def __init__(self) -> None:
        super().__init__(role=AgentRole.DISCOVERY, name="Discovery")

    async def handle_task(self, session: Session, task: Task) -> None:
        self.log("Discovering sources...")
        await self.emit_tool_call(
            session.id,
            "search",
            {"query": session.user_goal, "num_results": 3},
            task_id=task.id,
        )

    async def handle_tool_result(
        self, session: Session, tool_call: ToolCall, result: ToolResult
    ) -> None:
        if not tool_call.task_id:
            self.log("Tool result received without task_id", level="warning")
            return
        if result.status == "success":
            urls = [item["url"] for item in result.output]
            self.log(f"Found {len(urls)} URLs")
            await self.complete_task(session.id, tool_call.task_id, urls)
        else:
            self.log(f"Search failed: {result.output}", level="error")
            await self.fail_task(
                session.id, tool_call.task_id, f"Search failed: {result.output}"
            )


class CrawlerAgent(BaseAgent):
    def __init__(self) -> None:
        super().__init__(role=AgentRole.CRAWLER, name="Crawler")
        self._pending_crawls: dict[str, dict[str, Any]] = {}

    async def handle_task(self, session: Session, task: Task) -> None:
        urls: list[str] = []
        for dep_id in task.dependencies:
            dep_task = session.tasks.get(dep_id)
            if dep_task and dep_task.status == TaskStatus.COMPLETED:
                if isinstance(dep_task.result, list):
                    urls.extend(dep_task.result)

        if not urls:
            self.log("No URLs to crawl from dependencies")
            await self.complete_task(session.id, task.id, [])
            return

        self.log(f"Crawling {len(urls)} URLs...")
        self._pending_crawls[task.id] = {"total": len(urls), "results": []}

        for url in urls:
            await self.emit_tool_call(
                session.id, "browser", {"url": url}, task_id=task.id
            )

    async def handle_tool_result(
        self, session: Session, tool_call: ToolCall, result: ToolResult
    ) -> None:
        task_id = tool_call.task_id
        if not task_id or task_id not in self._pending_crawls:
            return

        state = self._pending_crawls[task_id]
        if result.status == "success":
            state["results"].append(result.output)

        if len(state["results"]) >= state["total"]:
            await self.complete_task(session.id, task_id, state["results"])
            del self._pending_crawls[task_id]


class UnderstandingAgent(BaseAgent):
    def __init__(self) -> None:
        super().__init__(role=AgentRole.UNDERSTANDING, name="Understanding")

    async def handle_task(self, session: Session, task: Task) -> None:
        pages: list[dict[str, Any]] = []
        for dep_id in task.dependencies:
            dep_task = session.tasks.get(dep_id)
            if dep_task and dep_task.result and isinstance(dep_task.result, list):
                pages.extend(dep_task.result)

        self.log(f"Analyzing {len(pages)} pages...")
        extracted = [
            {
                "url": page.get("url"),
                "summary": mock_llm_call(page.get("content", "")[:200], "understanding"),
            }
            for page in pages
        ]

        await self.complete_task(session.id, task.id, extracted)


class ReasoningAgent(BaseAgent):
    def __init__(self, memory_store: MemoryStore) -> None:
        super().__init__(role=AgentRole.REASONING, name="Reasoning")
        self.memory_store = memory_store

    async def handle_task(self, session: Session, task: Task) -> None:
        info_list: list[dict[str, Any]] = []
        for dep_id in task.dependencies:
            dep_task = session.tasks.get(dep_id)
            if dep_task and dep_task.result and isinstance(dep_task.result, list):
                info_list.extend(dep_task.result)

        self.log(f"Validating {len(info_list)} facts...")
        validated_facts: list[str] = []
        for info in info_list:
            fact_content = f"Validated: {info.get('summary', '')}"
            k_item = KnowledgeItem(
                content=fact_content,
                source_url=info.get("url"),
                confidence=0.9,
            )
            self.memory_store.add(k_item)
            session.metrics.knowledge_items_added += 1
            validated_facts.append(fact_content)

        await self.complete_task(session.id, task.id, validated_facts)


class SynthesisAgent(BaseAgent):
    def __init__(self) -> None:
        super().__init__(role=AgentRole.SYNTHESIS, name="Synthesis")

    async def handle_task(self, session: Session, task: Task) -> None:
        facts: list[str] = []
        for dep_id in task.dependencies:
            dep_task = session.tasks.get(dep_id)
            if dep_task and dep_task.result and isinstance(dep_task.result, list):
                facts.extend(dep_task.result)

        self.log(f"Synthesizing report from {len(facts)} facts...")
        lines = [f"FINAL REPORT: {session.user_goal}", "=" * 60, ""]
        for i, fact in enumerate(facts, 1):
            lines.append(f"  {i}. {fact}")
        lines.append("")
        lines.append(f"Total facts: {len(facts)}")
        lines.append(f"Session metrics: {session.metrics.model_dump_json()}")

        await self.complete_task(session.id, task.id, "\n".join(lines))

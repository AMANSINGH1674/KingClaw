"""Integration test: full pipeline end-to-end."""

import pytest

from kingclaw.agents.impl import (
    CrawlerAgent,
    DiscoveryAgent,
    PlannerAgent,
    ReasoningAgent,
    SynthesisAgent,
    UnderstandingAgent,
)
from kingclaw.config import GatewayConfig, RetryConfig
from kingclaw.gateway.core import KingclawGateway
from kingclaw.memory.store import MemoryStore
from kingclaw.tools.web import TOOL_METADATA
from kingclaw.types import AgentRole, TaskStatus


def build_test_gateway() -> tuple[KingclawGateway, MemoryStore]:
    memory_store = MemoryStore()
    config = GatewayConfig(
        retry=RetryConfig(max_retries=1, base_delay_seconds=0.1),
        session_timeout_seconds=15.0,
    )
    gateway = KingclawGateway(config=config)

    for name, meta in TOOL_METADATA.items():
        gateway.register_tool(name, meta["func"])

    agents_with_tools = [
        (PlannerAgent(), []),
        (DiscoveryAgent(), ["search"]),
        (CrawlerAgent(), ["browser"]),
        (UnderstandingAgent(), []),
        (ReasoningAgent(memory_store), []),
        (SynthesisAgent(), []),
    ]
    for agent, tools in agents_with_tools:
        agent.set_gateway(gateway)
        gateway.register_agent(agent, allowed_tools=tools)

    return gateway, memory_store


class TestFullPipeline:
    @pytest.mark.asyncio
    async def test_end_to_end_session(self):
        gateway, memory_store = build_test_gateway()

        session = await gateway.run_session(
            "Research solid state batteries 2024-2025"
        )
        session = await gateway.wait_for_completion(session.id, timeout=15.0)

        # All 6 tasks should complete
        assert len(session.tasks) == 6
        completed = [
            t for t in session.tasks.values() if t.status == TaskStatus.COMPLETED
        ]
        assert len(completed) == 6

        # Metrics should be populated
        assert session.metrics.tasks_created == 6
        assert session.metrics.tasks_completed == 6
        assert session.metrics.tasks_failed == 0
        assert session.metrics.tool_calls >= 4  # 1 search + 3 browser
        assert session.metrics.knowledge_items_added == 3

        # Memory store should have items
        assert memory_store.size == 3

        # Synthesis task should have a report
        synthesis_tasks = [
            t
            for t in session.tasks.values()
            if t.assigned_to == AgentRole.SYNTHESIS
        ]
        assert len(synthesis_tasks) == 1
        report = synthesis_tasks[0].result
        assert "FINAL REPORT" in report
        assert "Total facts: 3" in report

    @pytest.mark.asyncio
    async def test_events_are_recorded(self):
        gateway, _ = build_test_gateway()
        session = await gateway.run_session("test events")
        await gateway.wait_for_completion(session.id, timeout=15.0)

        # Should have many events
        assert len(session.events) > 10

        # Should have task_created, task_updated, tool_called, tool_result events
        event_types = {e.type.value for e in session.events}
        assert "task_created" in event_types
        assert "task_updated" in event_types
        assert "tool_called" in event_types
        assert "tool_result" in event_types

    @pytest.mark.asyncio
    async def test_session_serializable(self):
        gateway, _ = build_test_gateway()
        session = await gateway.run_session("test serialization")
        await gateway.wait_for_completion(session.id, timeout=15.0)

        # Should serialize without errors
        json_str = session.model_dump_json()
        assert len(json_str) > 100

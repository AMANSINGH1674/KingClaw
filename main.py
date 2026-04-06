"""KingClaw entry point: bootstrap gateway, register agents, run session."""

import asyncio
import logging
import sys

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
from kingclaw.types import AgentRole

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger("main")


def build_gateway(memory_store: MemoryStore) -> KingclawGateway:
    """Wire up the full gateway with agents and tools."""
    config = GatewayConfig(
        retry=RetryConfig(max_retries=2, base_delay_seconds=0.5),
        session_timeout_seconds=60.0,
    )
    gateway = KingclawGateway(config=config)

    # Register tools from metadata
    for name, meta in TOOL_METADATA.items():
        gateway.register_tool(
            name,
            meta["func"],
            concurrent_safe=meta.get("concurrent_safe", True),
            timeout_seconds=meta.get("timeout_seconds", 30.0),
        )

    # Register agents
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

    return gateway


async def main() -> None:
    logger.info("Initializing KingClaw...")

    memory_store = MemoryStore()
    gateway = build_gateway(memory_store)

    user_goal = "Research the latest advancements in Solid State Batteries from 2024-2025"
    logger.info(f"Starting session: {user_goal}")

    session = await gateway.run_session(user_goal)

    # Wait for proper completion instead of sleeping
    session = await gateway.wait_for_completion(session.id, timeout=30.0)

    # Summary
    logger.info("\n=== SESSION SUMMARY ===")
    completed = sum(1 for t in session.tasks.values() if t.status.value == "completed")
    logger.info(f"Completed: {completed} / {len(session.tasks)}")

    for task in session.tasks.values():
        logger.info(f"  - {task.description} [{task.status.value}]")
        if task.assigned_to == AgentRole.SYNTHESIS and task.status.value == "completed":
            print("\n--- FINAL REPORT ---\n")
            print(task.result)
            print("\n--------------------\n")

    # Metrics
    m = session.metrics
    logger.info(
        f"Metrics: {m.tasks_created} created, {m.tasks_completed} completed, "
        f"{m.tasks_failed} failed, {m.tool_calls} tool calls, "
        f"{m.total_tool_duration_ms:.0f}ms total tool time, "
        f"{m.knowledge_items_added} knowledge items, {m.retries} retries"
    )

    # Save session log
    session_dump = session.model_dump_json(indent=2)
    with open("session_log.json", "w") as f:
        f.write(session_dump)
    logger.info("Session log saved to session_log.json")


if __name__ == "__main__":
    asyncio.run(main())

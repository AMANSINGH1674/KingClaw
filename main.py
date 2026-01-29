import asyncio
import logging
import json
import sys
from kingclaw.gateway.core import KingclawGateway
from kingclaw.agents.impl import (
    PlannerAgent, DiscoveryAgent, CrawlerAgent, 
    UnderstandingAgent, ReasoningAgent, SynthesisAgent
)
from kingclaw.tools.web import search_tool, browser_tool
from kingclaw.memory.store import MemoryStore
from kingclaw.types import AgentRole

# Configure Logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("main")

async def main():
    logger.info("Initializing Kingclaw System...")
    
    # 1. Initialize Infrastructure
    gateway = KingclawGateway()
    memory_store = MemoryStore()

    # 2. Register Tools
    gateway.register_tool("search", search_tool)
    gateway.register_tool("browser", browser_tool)

    # 3. Initialize and Register Agents
    # Planner
    planner = PlannerAgent()
    planner.set_gateway(gateway)
    gateway.register_agent(planner, allowed_tools=[]) # Planner doesn't use tools directly

    # Discovery
    discovery = DiscoveryAgent()
    discovery.set_gateway(gateway)
    gateway.register_agent(discovery, allowed_tools=["search"])

    # Crawler
    crawler = CrawlerAgent()
    crawler.set_gateway(gateway)
    gateway.register_agent(crawler, allowed_tools=["browser"])

    # Understanding
    understanding = UnderstandingAgent()
    understanding.set_gateway(gateway)
    gateway.register_agent(understanding, allowed_tools=[])

    # Reasoning
    reasoning = ReasoningAgent(memory_store)
    reasoning.set_gateway(gateway)
    gateway.register_agent(reasoning, allowed_tools=[])

    # Synthesis
    synthesis = SynthesisAgent()
    synthesis.set_gateway(gateway)
    gateway.register_agent(synthesis, allowed_tools=[])

    # 4. Start Session
    user_goal = "Research the latest advancements in Solid State Batteries from 2024-2025"
    logger.info(f"Starting Session with Goal: {user_goal}")
    
    session = await gateway.run_session(user_goal)

    # 5. Wait for completion (Simulation loop)
    # In a real event loop, we'd wait for a termination signal.
    # Here we just wait a bit for async tasks to propagate.
    # A better way is to monitor the session status or wait for the 'final report' task.
    
    # Let's poll for the Synthesis task completion
    try:
        # Wait enough time for the mock pipeline to finish
        # Discovery(1s) + Crawl(1s*N) + Others(fast)
        # With 3 results, maybe 5-6 seconds.
        await asyncio.sleep(8) 
        
        # Check results
        logger.info("\n=== SESSION SUMMARY ===")
        completed_tasks = [t for t in session.tasks.values() if t.status == "completed"]
        logger.info(f"Completed Tasks: {len(completed_tasks)} / {len(session.tasks)}")
        
        for task in session.tasks.values():
            logger.info(f"- Task {task.description} [{task.status}]")
            if task.assigned_to == AgentRole.SYNTHESIS and task.status == "completed":
                print("\n--- FINAL REPORT ---\n")
                print(task.result)
                print("\n--------------------\n")

        # 6. Save Session for Replay/Debugging
        session_dump = session.model_dump_json(indent=2)
        with open("session_log.json", "w") as f:
            f.write(session_dump)
        logger.info("Session log saved to session_log.json")

    except Exception as e:
        logger.error(f"Runtime error: {e}")

if __name__ == "__main__":
    asyncio.run(main())

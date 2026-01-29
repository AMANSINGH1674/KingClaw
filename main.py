import asyncio
import logging
import sys
import os

# Ensure the package is in the path
sys.path.append(os.getcwd())

from kingclaw.gateway.core import KingclawGateway
from kingclaw.agents.impl import (
    PlannerAgent,
    DiscoveryAgent,
    CrawlerAgent,
    UnderstandingAgent,
    ReasoningAgent,
    SynthesisAgent
)
from kingclaw.memory.store import MemoryStore
from kingclaw.types import MessageType

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("KingclawMain")

async def main():
    logger.info("Initializing Kingclaw System...")
    
    # 1. Initialize Infrastructure
    memory_store = MemoryStore()
    gateway = KingclawGateway()

    # 2. Initialize Agents
    planner = PlannerAgent()
    discovery = DiscoveryAgent()
    crawler = CrawlerAgent()
    understanding = UnderstandingAgent()
    reasoning = ReasoningAgent(memory_store=memory_store)
    synthesis = SynthesisAgent()

    # 3. Register Agents with Gateway
    gateway.register_agent(planner)
    gateway.register_agent(discovery)
    gateway.register_agent(crawler)
    gateway.register_agent(understanding)
    gateway.register_agent(reasoning)
    gateway.register_agent(synthesis)

    # 4. Define User Goal
    user_goal = "Research the architecture of autonomous AI agents."
    logger.info(f"Starting session with goal: {user_goal}")

    # 5. Run Session
    session = await gateway.run_session(user_goal)

    # 6. Output Final Result
    logger.info("Session complete. Checking results...")
    
    # Find the final synthesis message
    final_msg = None
    for msg in session.messages:
        if msg.role == "synthesis" and msg.type == MessageType.RESULT:
            final_msg = msg
            break
            
    if final_msg:
        print("\n" + "="*50)
        print("FINAL SYNTHESIS OUTPUT:")
        print("="*50)
        print(final_msg.content)
        print("="*50 + "\n")
    else:
        logger.warning("No synthesis output found.")

if __name__ == "__main__":
    asyncio.run(main())

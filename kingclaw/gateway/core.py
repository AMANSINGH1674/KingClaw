import asyncio
from typing import Dict, List, Optional
from kingclaw.types import Session, Message, AgentRole, MessageType
from kingclaw.agents.base import BaseAgent
import logging

logger = logging.getLogger(__name__)

class KingclawGateway:
    def __init__(self):
        self.agents: Dict[AgentRole, BaseAgent] = {}
        self.sessions: Dict[str, Session] = {}
        self.event_loop = asyncio.get_event_loop()

    def register_agent(self, agent: BaseAgent):
        """Registers an agent with the gateway."""
        self.agents[agent.role] = agent
        logger.info(f"[Gateway] Registered agent: {agent.name} ({agent.role})")

    def create_session(self, user_goal: str) -> Session:
        """Creates a new session for a user goal."""
        import uuid
        session_id = str(uuid.uuid4())
        session = Session(id=session_id, user_goal=user_goal)
        self.sessions[session_id] = session
        logger.info(f"[Gateway] Created session {session_id} for goal: {user_goal}")
        return session

    def get_session(self, session_id: str) -> Optional[Session]:
        return self.sessions.get(session_id)

    async def dispatch(self, session_id: str, message: Message):
        """
        Dispatches a message to the appropriate agent(s) or handles it internally.
        This is the core routing logic.
        """
        session = self.get_session(session_id)
        if not session:
            logger.error(f"[Gateway] Session {session_id} not found")
            return

        # Add message to session history
        session.messages.append(message)
        logger.info(f"[Gateway] Processing message: {message.type} from {message.role}")

        # Routing Logic
        # 1. If message is from USER, send to PLANNER to start/update plan
        if message.role == AgentRole.USER:
            await self._route_to_agent(AgentRole.PLANNER, message, session)
        
        # 2. If message is a PLAN from PLANNER, distribute tasks or start first task
        elif message.type == MessageType.PLAN and message.role == AgentRole.PLANNER:
            logger.info("[Gateway] Received plan. Orchestrating execution...")
            # In a real system, we'd iterate through tasks. 
            # For now, let's assume the plan triggers the Discovery Agent
            await self._route_to_agent(AgentRole.DISCOVERY, message, session)

        # 3. If message is RESULTS from DISCOVERY, send to CRAWLER
        elif message.role == AgentRole.DISCOVERY and message.type == MessageType.RESULT:
             await self._route_to_agent(AgentRole.CRAWLER, message, session)

        # 4. If message is content from CRAWLER, send to UNDERSTANDING
        elif message.role == AgentRole.CRAWLER and message.type == MessageType.RESULT:
            await self._route_to_agent(AgentRole.UNDERSTANDING, message, session)

        # 5. If message is structured data from UNDERSTANDING, send to REASONING
        elif message.role == AgentRole.UNDERSTANDING and message.type == MessageType.RESULT:
            await self._route_to_agent(AgentRole.REASONING, message, session)

        # 6. If message is validated facts from REASONING, send to SYNTHESIS
        elif message.role == AgentRole.REASONING and message.type == MessageType.RESULT:
            await self._route_to_agent(AgentRole.SYNTHESIS, message, session)
        
        # 7. If SYNTHESIS is done, we are finished (or return to user)
        elif message.role == AgentRole.SYNTHESIS and message.type == MessageType.RESULT:
            logger.info("[Gateway] Synthesis complete. Ready to return to user.")
            # Here we might emit a final event or just log it

    async def _route_to_agent(self, target_role: AgentRole, message: Message, session: Session):
        agent = self.agents.get(target_role)
        if not agent:
            logger.error(f"[Gateway] No agent found for role {target_role}")
            return

        try:
            response = await agent.process(message, session)
            if response:
                await self.dispatch(session.id, response)
        except Exception as e:
            logger.error(f"[Gateway] Error in agent {target_role}: {e}")
            error_msg = Message(
                role=AgentRole.SYSTEM,
                type=MessageType.ERROR,
                content=str(e)
            )
            session.messages.append(error_msg)

    async def run_session(self, user_goal: str):
        """Entry point to run a session."""
        session = self.create_session(user_goal)
        initial_msg = Message(
            role=AgentRole.USER,
            type=MessageType.TASK,
            content=user_goal
        )
        await self.dispatch(session.id, initial_msg)
        return session

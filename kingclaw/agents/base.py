from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional
from kingclaw.types import AgentRole, Message, MessageType, Session
import logging

logger = logging.getLogger(__name__)

class BaseAgent(ABC):
    def __init__(self, role: AgentRole, name: str):
        self.role = role
        self.name = name
        self.tools: Dict[str, Any] = {}
        self.memory: List[Message] = []

    def register_tool(self, tool_name: str, tool_func: Any):
        """Registers a tool for the agent to use."""
        self.tools[tool_name] = tool_func
        logger.info(f"[{self.name}] Registered tool: {tool_name}")

    @abstractmethod
    async def process(self, message: Message, session: Session) -> Optional[Message]:
        """
        Process an incoming message and return a response.
        Must be implemented by subclasses.
        """
        pass

    def log(self, content: str, level: str = "info"):
        """Emits a log message."""
        # In a real system, this might send a structured log message to the gateway
        if level == "error":
            logger.error(f"[{self.name}] {content}")
        else:
            logger.info(f"[{self.name}] {content}")

    async def execute_tool(self, tool_name: str, **kwargs) -> Any:
        """Executes a registered tool."""
        if tool_name not in self.tools:
            raise ValueError(f"Tool {tool_name} not found in agent {self.name}")
        
        self.log(f"Executing tool: {tool_name} with args: {kwargs}")
        try:
            result = await self.tools[tool_name](**kwargs)
            return result
        except Exception as e:
            self.log(f"Tool execution failed: {e}", level="error")
            raise e

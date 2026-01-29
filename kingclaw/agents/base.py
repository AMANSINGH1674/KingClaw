from abc import ABC, abstractmethod
from typing import Any, Optional, List
from kingclaw.types import (
    AgentRole, Session, Task, Event, EventType, 
    ToolCall, ToolResult, TaskStatus
)
import logging

logger = logging.getLogger(__name__)

class BaseAgent(ABC):
    def __init__(self, role: AgentRole, name: str):
        self.role = role
        self.name = name
        self.gateway = None # Set by Gateway upon registration

    def set_gateway(self, gateway):
        self.gateway = gateway

    @abstractmethod
    async def handle_task(self, session: Session, task: Task):
        """
        Process an assigned task.
        Must be implemented by subclasses.
        """
        pass

    async def handle_tool_result(self, session: Session, tool_call: ToolCall, result: ToolResult):
        """
        Handle the result of a tool call.
        Default implementation logs it; override if complex logic needed.
        """
        logger.info(f"[{self.name}] Received tool result for {tool_call.tool_name}: {result.status}")

    async def emit_tool_call(self, session_id: str, tool_name: str, arguments: dict, task_id: Optional[str] = None):
        """Helper to emit a TOOL_CALLED event."""
        if not self.gateway:
            raise RuntimeError("Gateway not linked")

        tool_call = ToolCall(
            tool_name=tool_name,
            arguments=arguments,
            agent=self.role,
            task_id=task_id
        )
        
        event = Event(
            type=EventType.TOOL_CALLED,
            source=self.role,
            content=tool_call,
            task_id=task_id
        )
        await self.gateway.emit_event(session_id, event)

    async def emit_subtask(self, session_id: str, task: Task):
        """Helper to emit a TASK_CREATED event for a subtask."""
        if not self.gateway:
            raise RuntimeError("Gateway not linked")
            
        event = Event(
            type=EventType.TASK_CREATED,
            source=self.role,
            content=task
        )
        await self.gateway.emit_event(session_id, event)

    async def complete_task(self, session_id: str, task_id: str, result: Any):
        """Helper to mark a task as COMPLETED."""
        if not self.gateway:
            raise RuntimeError("Gateway not linked")
            
        update_content = {
            "status": TaskStatus.COMPLETED,
            "result": result
        }
        
        event = Event(
            type=EventType.TASK_UPDATED,
            source=self.role,
            content=update_content,
            task_id=task_id
        )
        await self.gateway.emit_event(session_id, event)

    def log(self, content: str, level: str = "info"):
        if level == "error":
            logger.error(f"[{self.name}] {content}")
        else:
            logger.info(f"[{self.name}] {content}")

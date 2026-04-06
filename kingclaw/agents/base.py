"""BaseAgent contract with helper methods for tool calls, subtasks, and completion."""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from typing import Any, Optional

from kingclaw.types import (
    AgentRole,
    Event,
    EventType,
    Session,
    Task,
    TaskStatus,
    ToolCall,
    ToolResult,
)

logger = logging.getLogger(__name__)


class BaseAgent(ABC):
    def __init__(self, role: AgentRole, name: str) -> None:
        self.role = role
        self.name = name
        self.gateway: Any = None  # Set by Gateway upon registration

    def set_gateway(self, gateway: Any) -> None:
        self.gateway = gateway

    @abstractmethod
    async def handle_task(self, session: Session, task: Task) -> None:
        """Process an assigned task. Must be implemented by subclasses."""

    async def handle_tool_result(
        self, session: Session, tool_call: ToolCall, result: ToolResult
    ) -> None:
        """Handle the result of a tool call. Override for complex logic."""
        logger.info(
            f"[{self.name}] Tool result for {tool_call.tool_name}: {result.status}"
        )

    # --- Helpers ---

    def _ensure_gateway(self) -> None:
        if not self.gateway:
            raise RuntimeError(f"Agent '{self.name}' has no linked gateway")

    async def emit_tool_call(
        self,
        session_id: str,
        tool_name: str,
        arguments: dict[str, Any],
        task_id: Optional[str] = None,
    ) -> None:
        self._ensure_gateway()
        tool_call = ToolCall(
            tool_name=tool_name,
            arguments=arguments,
            agent=self.role,
            task_id=task_id,
        )
        event = Event(
            type=EventType.TOOL_CALLED,
            source=self.role,
            content=tool_call,
            task_id=task_id,
        )
        await self.gateway.emit_event(session_id, event)

    async def emit_subtask(self, session_id: str, task: Task) -> None:
        self._ensure_gateway()
        event = Event(
            type=EventType.TASK_CREATED,
            source=self.role,
            content=task,
        )
        await self.gateway.emit_event(session_id, event)

    async def complete_task(
        self, session_id: str, task_id: str, result: Any
    ) -> None:
        self._ensure_gateway()
        event = Event(
            type=EventType.TASK_UPDATED,
            source=self.role,
            content={"status": TaskStatus.COMPLETED, "result": result},
            task_id=task_id,
        )
        await self.gateway.emit_event(session_id, event)

    async def fail_task(
        self, session_id: str, task_id: str, error: str
    ) -> None:
        self._ensure_gateway()
        event = Event(
            type=EventType.TASK_UPDATED,
            source=self.role,
            content={"status": TaskStatus.FAILED, "result": error},
            task_id=task_id,
        )
        await self.gateway.emit_event(session_id, event)

    def log(self, content: str, level: str = "info") -> None:
        getattr(logger, level, logger.info)(f"[{self.name}] {content}")

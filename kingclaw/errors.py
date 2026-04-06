"""Custom error hierarchy for KingClaw."""

from typing import Any, Optional


class KingclawError(Exception):
    """Base error for all KingClaw operations."""

    def __init__(self, message: str, *, context: Optional[dict[str, Any]] = None) -> None:
        super().__init__(message)
        self.context = context or {}


class GatewayError(KingclawError):
    """Errors originating from the Gateway control plane."""


class SessionNotFoundError(GatewayError):
    """Raised when a session ID does not exist."""

    def __init__(self, session_id: str) -> None:
        super().__init__(f"Session {session_id} not found", context={"session_id": session_id})


class AgentError(KingclawError):
    """Errors originating from agent execution."""


class AgentNotRegisteredError(GatewayError):
    """Raised when dispatching to an unregistered agent role."""

    def __init__(self, role: str) -> None:
        super().__init__(f"Agent {role} not registered", context={"role": role})


class ToolError(KingclawError):
    """Errors originating from tool execution."""


class ToolNotFoundError(ToolError):
    """Raised when a requested tool does not exist in the registry."""

    def __init__(self, tool_name: str) -> None:
        super().__init__(f"Tool '{tool_name}' not found", context={"tool_name": tool_name})


class ToolPermissionError(ToolError):
    """Raised when an agent attempts to call an unauthorized tool."""

    def __init__(self, agent_role: str, tool_name: str) -> None:
        super().__init__(
            f"Agent '{agent_role}' is not authorized to call tool '{tool_name}'",
            context={"agent_role": agent_role, "tool_name": tool_name},
        )


class ToolExecutionError(ToolError):
    """Raised when a tool call fails during execution."""

    def __init__(self, tool_name: str, cause: Exception) -> None:
        super().__init__(
            f"Tool '{tool_name}' execution failed: {cause}",
            context={"tool_name": tool_name, "cause": str(cause)},
        )


class TaskError(KingclawError):
    """Errors related to task lifecycle."""


class TaskDependencyError(TaskError):
    """Raised when a task's dependencies cannot be resolved."""

    def __init__(self, task_id: str, missing_deps: list[str]) -> None:
        super().__init__(
            f"Task {task_id} has unresolved dependencies: {missing_deps}",
            context={"task_id": task_id, "missing_deps": missing_deps},
        )


class MaxRetriesExceededError(TaskError):
    """Raised when a task exceeds its retry budget."""

    def __init__(self, task_id: str, max_retries: int) -> None:
        super().__init__(
            f"Task {task_id} exceeded max retries ({max_retries})",
            context={"task_id": task_id, "max_retries": max_retries},
        )


class MemoryError(KingclawError):
    """Errors related to the memory/knowledge store."""

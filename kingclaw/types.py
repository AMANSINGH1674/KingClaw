"""Core Pydantic models for KingClaw: Task, Event, Session, Knowledge."""

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Optional
import uuid

from pydantic import BaseModel, Field


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _new_id() -> str:
    return str(uuid.uuid4())


# --- Enums ---


class AgentRole(str, Enum):
    PLANNER = "planner"
    DISCOVERY = "discovery"
    CRAWLER = "crawler"
    UNDERSTANDING = "understanding"
    REASONING = "reasoning"
    SYNTHESIS = "synthesis"
    USER = "user"
    SYSTEM = "system"


class TaskStatus(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    BLOCKED = "blocked"  # waiting on unmet dependencies


class TaskPriority(int, Enum):
    LOW = 0
    NORMAL = 1
    HIGH = 2
    CRITICAL = 3


class EventType(str, Enum):
    TASK_CREATED = "task_created"
    TASK_UPDATED = "task_updated"
    AGENT_DECISION = "agent_decision"
    TOOL_CALLED = "tool_called"
    TOOL_RESULT = "tool_result"
    KNOWLEDGE_ADDED = "knowledge_added"
    ERROR = "error"
    SYSTEM_LOG = "system_log"
    SESSION_COMPLETED = "session_completed"
    HOOK_EXECUTED = "hook_executed"


class ToolConcurrency(str, Enum):
    """Whether a tool can safely run concurrently with others."""

    CONCURRENT = "concurrent"
    EXCLUSIVE = "exclusive"


# --- Core Models ---


class Task(BaseModel):
    id: str = Field(default_factory=_new_id)
    description: str
    assigned_to: Optional[AgentRole] = None
    status: TaskStatus = TaskStatus.PENDING
    priority: TaskPriority = TaskPriority.NORMAL
    input_data: Optional[dict[str, Any]] = None
    result: Optional[Any] = None
    dependencies: list[str] = Field(default_factory=list)
    retry_count: int = 0
    max_retries: int = 3
    created_at: datetime = Field(default_factory=_utc_now)
    updated_at: datetime = Field(default_factory=_utc_now)
    metadata: dict[str, Any] = Field(default_factory=dict)


class Event(BaseModel):
    id: str = Field(default_factory=_new_id)
    type: EventType
    source: AgentRole
    content: Any
    task_id: Optional[str] = None
    timestamp: datetime = Field(default_factory=_utc_now)
    metadata: dict[str, Any] = Field(default_factory=dict)


class ToolCall(BaseModel):
    id: str = Field(default_factory=_new_id)
    tool_name: str
    arguments: dict[str, Any]
    agent: AgentRole
    task_id: Optional[str] = None
    timestamp: datetime = Field(default_factory=_utc_now)


class ToolResult(BaseModel):
    call_id: str
    output: Any
    status: str = "success"
    duration_ms: float = 0.0
    timestamp: datetime = Field(default_factory=_utc_now)


class SessionMetrics(BaseModel):
    """Accumulated metrics for a session run."""

    tasks_created: int = 0
    tasks_completed: int = 0
    tasks_failed: int = 0
    tool_calls: int = 0
    tool_errors: int = 0
    total_tool_duration_ms: float = 0.0
    knowledge_items_added: int = 0
    retries: int = 0


class Session(BaseModel):
    id: str
    user_goal: str
    created_at: datetime = Field(default_factory=_utc_now)
    events: list[Event] = Field(default_factory=list)
    tasks: dict[str, Task] = Field(default_factory=dict)
    context: dict[str, Any] = Field(default_factory=dict)
    active_tasks: list[str] = Field(default_factory=list)
    metrics: SessionMetrics = Field(default_factory=SessionMetrics)


# --- Knowledge Models ---


class KnowledgeItem(BaseModel):
    id: str = Field(default_factory=_new_id)
    content: str
    source_url: Optional[str] = None
    confidence: float = 1.0
    contradictions: list[str] = Field(default_factory=list)
    supersedes: Optional[str] = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    timestamp: datetime = Field(default_factory=_utc_now)

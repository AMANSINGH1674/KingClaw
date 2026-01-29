from enum import Enum
from typing import Any, Dict, List, Optional, Union
from pydantic import BaseModel, Field
from datetime import datetime
import uuid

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

class EventType(str, Enum):
    TASK_CREATED = "task_created"
    TASK_UPDATED = "task_updated"
    AGENT_DECISION = "agent_decision"
    TOOL_CALLED = "tool_called"
    TOOL_RESULT = "tool_result"
    KNOWLEDGE_ADDED = "knowledge_added"
    ERROR = "error"
    SYSTEM_LOG = "system_log"

# --- Core Models ---

class Task(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    description: str
    assigned_to: Optional[AgentRole] = None
    status: TaskStatus = TaskStatus.PENDING
    input_data: Optional[Dict[str, Any]] = None
    result: Optional[Any] = None
    dependencies: List[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)
    metadata: Dict[str, Any] = Field(default_factory=dict)

class Event(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    type: EventType
    source: AgentRole
    content: Any
    task_id: Optional[str] = None
    timestamp: datetime = Field(default_factory=datetime.now)
    metadata: Dict[str, Any] = Field(default_factory=dict)

class ToolCall(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    tool_name: str
    arguments: Dict[str, Any]
    agent: AgentRole
    task_id: Optional[str] = None
    timestamp: datetime = Field(default_factory=datetime.now)

class ToolResult(BaseModel):
    call_id: str
    output: Any
    status: str = "success" # success, error
    timestamp: datetime = Field(default_factory=datetime.now)

class Session(BaseModel):
    id: str
    user_goal: str
    created_at: datetime = Field(default_factory=datetime.now)
    events: List[Event] = Field(default_factory=list)
    tasks: Dict[str, Task] = Field(default_factory=dict) # Map ID to Task
    context: Dict[str, Any] = Field(default_factory=dict)
    active_tasks: List[str] = Field(default_factory=list) # IDs of tasks in progress

# --- Knowledge Models ---

class KnowledgeItem(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    content: str
    source_url: Optional[str] = None
    confidence: float = 1.0
    contradictions: List[str] = Field(default_factory=list) # IDs of conflicting items
    supersedes: Optional[str] = None # ID of item this updates
    metadata: Dict[str, Any] = Field(default_factory=dict)
    timestamp: datetime = Field(default_factory=datetime.now)

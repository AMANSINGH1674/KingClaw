from enum import Enum
from typing import Any, Dict, List, Optional, Union
from pydantic import BaseModel, Field
from datetime import datetime

class AgentRole(str, Enum):
    PLANNER = "planner"
    DISCOVERY = "discovery"
    CRAWLER = "crawler"
    UNDERSTANDING = "understanding"
    REASONING = "reasoning"
    SYNTHESIS = "synthesis"
    USER = "user"
    SYSTEM = "system"

class MessageType(str, Enum):
    TASK = "task"
    RESULT = "result"
    ERROR = "error"
    LOG = "log"
    PLAN = "plan"
    KNOWLEDGE = "knowledge"

class Message(BaseModel):
    id: str = Field(default_factory=lambda: str(datetime.now().timestamp()))
    role: AgentRole
    type: MessageType
    content: Any
    timestamp: datetime = Field(default_factory=datetime.now)
    metadata: Dict[str, Any] = Field(default_factory=dict)

class Task(BaseModel):
    id: str
    description: str
    assigned_to: Optional[AgentRole] = None
    status: str = "pending"  # pending, in_progress, completed, failed
    result: Optional[Any] = None
    dependencies: List[str] = Field(default_factory=list)

class Session(BaseModel):
    id: str
    user_goal: str
    created_at: datetime = Field(default_factory=datetime.now)
    messages: List[Message] = Field(default_factory=list)
    tasks: List[Task] = Field(default_factory=list)
    context: Dict[str, Any] = Field(default_factory=dict)

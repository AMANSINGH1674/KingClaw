"""Tests for KingClaw core types."""

from datetime import timezone

from kingclaw.types import (
    AgentRole,
    Event,
    EventType,
    KnowledgeItem,
    Session,
    SessionMetrics,
    Task,
    TaskPriority,
    TaskStatus,
    ToolCall,
    ToolResult,
)


class TestTask:
    def test_default_values(self):
        task = Task(description="test task")
        assert task.description == "test task"
        assert task.status == TaskStatus.PENDING
        assert task.priority == TaskPriority.NORMAL
        assert task.dependencies == []
        assert task.retry_count == 0
        assert task.max_retries == 3
        assert task.id  # auto-generated UUID

    def test_utc_timestamps(self):
        task = Task(description="test")
        assert task.created_at.tzinfo is not None
        assert task.created_at.tzinfo == timezone.utc

    def test_task_with_dependencies(self):
        task = Task(description="dep task", dependencies=["a", "b"])
        assert task.dependencies == ["a", "b"]

    def test_task_serialization(self):
        task = Task(description="test", assigned_to=AgentRole.PLANNER)
        data = task.model_dump()
        assert data["assigned_to"] == "planner"
        assert data["status"] == "pending"


class TestEvent:
    def test_creation(self):
        event = Event(
            type=EventType.TASK_CREATED,
            source=AgentRole.USER,
            content={"test": True},
        )
        assert event.type == EventType.TASK_CREATED
        assert event.source == AgentRole.USER
        assert event.timestamp.tzinfo == timezone.utc


class TestToolCall:
    def test_creation(self):
        tc = ToolCall(
            tool_name="search",
            arguments={"query": "test"},
            agent=AgentRole.DISCOVERY,
        )
        assert tc.tool_name == "search"
        assert tc.agent == AgentRole.DISCOVERY


class TestToolResult:
    def test_success(self):
        result = ToolResult(call_id="abc", output=["data"], status="success")
        assert result.status == "success"
        assert result.duration_ms == 0.0

    def test_error(self):
        result = ToolResult(call_id="abc", output="fail", status="error")
        assert result.status == "error"


class TestSession:
    def test_creation(self):
        session = Session(id="s1", user_goal="test goal")
        assert session.id == "s1"
        assert session.tasks == {}
        assert session.events == []
        assert isinstance(session.metrics, SessionMetrics)

    def test_metrics_default(self):
        m = SessionMetrics()
        assert m.tasks_created == 0
        assert m.tool_calls == 0
        assert m.retries == 0


class TestKnowledgeItem:
    def test_creation(self):
        item = KnowledgeItem(content="fact", source_url="http://example.com")
        assert item.content == "fact"
        assert item.confidence == 1.0
        assert item.contradictions == []

    def test_supersedes(self):
        item = KnowledgeItem(content="updated fact", supersedes="old-id")
        assert item.supersedes == "old-id"


class TestEnums:
    def test_agent_role_values(self):
        assert AgentRole.PLANNER.value == "planner"
        assert AgentRole.SYSTEM.value == "system"

    def test_task_status_includes_blocked(self):
        assert TaskStatus.BLOCKED.value == "blocked"

    def test_event_type_includes_session_completed(self):
        assert EventType.SESSION_COMPLETED.value == "session_completed"

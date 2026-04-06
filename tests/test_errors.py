"""Tests for the custom error hierarchy."""

from kingclaw.errors import (
    AgentError,
    GatewayError,
    KingclawError,
    MaxRetriesExceededError,
    SessionNotFoundError,
    TaskDependencyError,
    ToolExecutionError,
    ToolNotFoundError,
    ToolPermissionError,
)


class TestErrorHierarchy:
    def test_base_error(self):
        err = KingclawError("boom", context={"key": "val"})
        assert str(err) == "boom"
        assert err.context == {"key": "val"}

    def test_gateway_inherits(self):
        err = GatewayError("gw error")
        assert isinstance(err, KingclawError)

    def test_session_not_found(self):
        err = SessionNotFoundError("sess-123")
        assert "sess-123" in str(err)
        assert err.context["session_id"] == "sess-123"

    def test_tool_permission_error(self):
        err = ToolPermissionError("discovery", "admin_tool")
        assert "discovery" in str(err)
        assert "admin_tool" in str(err)
        assert err.context["agent_role"] == "discovery"

    def test_tool_not_found(self):
        err = ToolNotFoundError("nonexistent")
        assert "nonexistent" in str(err)

    def test_tool_execution_error(self):
        cause = ValueError("bad input")
        err = ToolExecutionError("search", cause)
        assert "search" in str(err)
        assert "bad input" in str(err)

    def test_task_dependency_error(self):
        err = TaskDependencyError("task-1", ["dep-a", "dep-b"])
        assert err.context["missing_deps"] == ["dep-a", "dep-b"]

    def test_max_retries_exceeded(self):
        err = MaxRetriesExceededError("task-1", 3)
        assert err.context["max_retries"] == 3

    def test_agent_error(self):
        err = AgentError("agent failed")
        assert isinstance(err, KingclawError)

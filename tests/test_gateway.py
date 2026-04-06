"""Tests for KingclawGateway: scheduling, dispatch, permissions, retry."""

import pytest

from kingclaw.config import GatewayConfig, RetryConfig
from kingclaw.errors import SessionNotFoundError
from kingclaw.gateway.core import KingclawGateway, RoutingTable
from kingclaw.types import (
    AgentRole,
    Event,
    EventType,
    Session,
    Task,
    TaskStatus,
    ToolCall,
)


# --- Helpers ---


class StubAgent:
    """Minimal agent for gateway tests."""

    def __init__(self, role: AgentRole, name: str = "stub"):
        self.role = role
        self.name = name
        self.handled_tasks: list[Task] = []
        self.handled_results: list[tuple] = []
        self.gateway = None

    def set_gateway(self, gw):
        self.gateway = gw

    async def handle_task(self, session: Session, task: Task):
        self.handled_tasks.append(task)

    async def handle_tool_result(self, session, tool_call, result):
        self.handled_results.append((tool_call, result))


class FailingAgent(StubAgent):
    async def handle_task(self, session: Session, task: Task):
        raise RuntimeError("agent exploded")


async def dummy_tool(**kwargs):
    return {"data": "ok"}


async def failing_tool(**kwargs):
    raise ValueError("tool broke")


# --- Tests ---


class TestRoutingTable:
    def test_add_and_get(self):
        rt = RoutingTable()
        rt.add_route(AgentRole.USER, EventType.TASK_CREATED, [AgentRole.PLANNER])
        targets = rt.get_targets(AgentRole.USER, EventType.TASK_CREATED)
        assert targets == [AgentRole.PLANNER]

    def test_missing_route(self):
        rt = RoutingTable()
        assert rt.get_targets(AgentRole.PLANNER, EventType.TOOL_CALLED) == []


class TestGatewaySession:
    def test_create_session(self):
        gw = KingclawGateway()
        session = gw.create_session("test goal")
        assert session.user_goal == "test goal"
        assert session.id in gw.sessions

    def test_get_session_not_found(self):
        gw = KingclawGateway()
        with pytest.raises(SessionNotFoundError):
            gw.get_session("nonexistent")

    def test_get_existing_session(self):
        gw = KingclawGateway()
        session = gw.create_session("test")
        assert gw.get_session(session.id) is session


class TestGatewayRegistration:
    def test_register_agent(self):
        gw = KingclawGateway()
        agent = StubAgent(AgentRole.PLANNER)
        gw.register_agent(agent, allowed_tools=["search"])
        assert AgentRole.PLANNER in gw.agents
        assert "search" in gw.agent_permissions[AgentRole.PLANNER]

    def test_register_agent_default_no_tools(self):
        gw = KingclawGateway()
        agent = StubAgent(AgentRole.PLANNER)
        gw.register_agent(agent)
        assert gw.agent_permissions[AgentRole.PLANNER] == set()

    def test_register_tool(self):
        gw = KingclawGateway()
        gw.register_tool("test_tool", dummy_tool, concurrent_safe=False)
        assert "test_tool" in gw.tool_registry
        assert gw.tool_metadata["test_tool"]["concurrent_safe"] is False


class TestGatewayTaskDispatch:
    @pytest.mark.asyncio
    async def test_dispatch_task_to_agent(self):
        gw = KingclawGateway()
        agent = StubAgent(AgentRole.PLANNER)
        gw.register_agent(agent)
        session = gw.create_session("test")

        event = Event(
            type=EventType.TASK_CREATED,
            source=AgentRole.USER,
            content=Task(description="plan it", assigned_to=AgentRole.PLANNER),
        )
        await gw.emit_event(session.id, event)

        assert len(agent.handled_tasks) == 1
        assert agent.handled_tasks[0].description == "plan it"

    @pytest.mark.asyncio
    async def test_blocked_on_unmet_dependencies(self):
        gw = KingclawGateway()
        agent = StubAgent(AgentRole.DISCOVERY)
        gw.register_agent(agent)
        session = gw.create_session("test")

        event = Event(
            type=EventType.TASK_CREATED,
            source=AgentRole.PLANNER,
            content=Task(
                description="discover",
                assigned_to=AgentRole.DISCOVERY,
                dependencies=["nonexistent-dep"],
            ),
        )
        await gw.emit_event(session.id, event)

        # Agent should NOT have been called
        assert len(agent.handled_tasks) == 0
        # Task should be BLOCKED
        task = list(session.tasks.values())[0]
        assert task.status == TaskStatus.BLOCKED

    @pytest.mark.asyncio
    async def test_unblocked_after_dependency_completes(self):
        gw = KingclawGateway()
        planner = StubAgent(AgentRole.PLANNER)
        discovery = StubAgent(AgentRole.DISCOVERY)
        gw.register_agent(planner)
        gw.register_agent(discovery)
        session = gw.create_session("test")

        # Create parent task
        parent = Task(description="plan", assigned_to=AgentRole.PLANNER)
        await gw.emit_event(
            session.id,
            Event(type=EventType.TASK_CREATED, source=AgentRole.USER, content=parent),
        )

        # Create child task depending on parent
        child = Task(
            description="discover",
            assigned_to=AgentRole.DISCOVERY,
            dependencies=[parent.id],
        )
        await gw.emit_event(
            session.id,
            Event(type=EventType.TASK_CREATED, source=AgentRole.PLANNER, content=child),
        )
        assert len(discovery.handled_tasks) == 0  # still blocked

        # Complete parent
        await gw.emit_event(
            session.id,
            Event(
                type=EventType.TASK_UPDATED,
                source=AgentRole.PLANNER,
                content={"status": TaskStatus.COMPLETED, "result": "done"},
                task_id=parent.id,
            ),
        )

        # Now child should have been dispatched
        assert len(discovery.handled_tasks) == 1

    @pytest.mark.asyncio
    async def test_agent_failure_emits_error_event(self):
        gw = KingclawGateway()
        agent = FailingAgent(AgentRole.PLANNER)
        gw.register_agent(agent)
        session = gw.create_session("test")

        event = Event(
            type=EventType.TASK_CREATED,
            source=AgentRole.USER,
            content=Task(description="will fail", assigned_to=AgentRole.PLANNER),
        )
        await gw.emit_event(session.id, event)

        error_events = [e for e in session.events if e.type == EventType.ERROR]
        assert len(error_events) == 1
        assert "exploded" in error_events[0].content


class TestGatewayToolExecution:
    @pytest.mark.asyncio
    async def test_permission_denied(self):
        gw = KingclawGateway()
        agent = StubAgent(AgentRole.DISCOVERY)
        gw.register_agent(agent, allowed_tools=[])  # no tools allowed
        gw.register_tool("search", dummy_tool)
        session = gw.create_session("test")

        tool_call = ToolCall(
            tool_name="search",
            arguments={"query": "test"},
            agent=AgentRole.DISCOVERY,
            task_id="t1",
        )
        event = Event(
            type=EventType.TOOL_CALLED,
            source=AgentRole.DISCOVERY,
            content=tool_call,
        )
        await gw.emit_event(session.id, event)

        assert session.metrics.tool_errors == 1
        assert len(agent.handled_results) == 1
        assert agent.handled_results[0][1].status == "error"

    @pytest.mark.asyncio
    async def test_tool_success(self):
        gw = KingclawGateway()
        agent = StubAgent(AgentRole.DISCOVERY)
        gw.register_agent(agent, allowed_tools=["search"])
        gw.register_tool("search", dummy_tool)
        session = gw.create_session("test")

        tool_call = ToolCall(
            tool_name="search",
            arguments={"query": "test"},
            agent=AgentRole.DISCOVERY,
        )
        event = Event(
            type=EventType.TOOL_CALLED,
            source=AgentRole.DISCOVERY,
            content=tool_call,
        )
        await gw.emit_event(session.id, event)

        assert session.metrics.tool_calls == 1
        assert session.metrics.tool_errors == 0
        assert len(agent.handled_results) == 1
        assert agent.handled_results[0][1].status == "success"

    @pytest.mark.asyncio
    async def test_tool_not_found(self):
        gw = KingclawGateway()
        agent = StubAgent(AgentRole.DISCOVERY)
        gw.register_agent(agent, allowed_tools=["nonexistent"])
        session = gw.create_session("test")

        tool_call = ToolCall(
            tool_name="nonexistent",
            arguments={},
            agent=AgentRole.DISCOVERY,
        )
        event = Event(
            type=EventType.TOOL_CALLED,
            source=AgentRole.DISCOVERY,
            content=tool_call,
        )
        await gw.emit_event(session.id, event)
        assert session.metrics.tool_errors == 1

    @pytest.mark.asyncio
    async def test_tool_execution_failure(self):
        gw = KingclawGateway()
        agent = StubAgent(AgentRole.DISCOVERY)
        gw.register_agent(agent, allowed_tools=["bad"])
        gw.register_tool("bad", failing_tool)
        session = gw.create_session("test")

        tool_call = ToolCall(
            tool_name="bad",
            arguments={},
            agent=AgentRole.DISCOVERY,
        )
        event = Event(
            type=EventType.TOOL_CALLED,
            source=AgentRole.DISCOVERY,
            content=tool_call,
        )
        await gw.emit_event(session.id, event)
        assert session.metrics.tool_errors == 1
        assert agent.handled_results[0][1].status == "error"


class TestGatewayCompletion:
    @pytest.mark.asyncio
    async def test_completion_signal(self):
        gw = KingclawGateway()
        agent = StubAgent(AgentRole.PLANNER)
        gw.register_agent(agent)
        session = gw.create_session("test")

        task = Task(description="only task", assigned_to=AgentRole.PLANNER)
        await gw.emit_event(
            session.id,
            Event(type=EventType.TASK_CREATED, source=AgentRole.USER, content=task),
        )

        # Complete it
        await gw.emit_event(
            session.id,
            Event(
                type=EventType.TASK_UPDATED,
                source=AgentRole.PLANNER,
                content={"status": TaskStatus.COMPLETED, "result": "done"},
                task_id=task.id,
            ),
        )

        # Should complete immediately
        result = await gw.wait_for_completion(session.id, timeout=1.0)
        assert result.id == session.id


class TestGatewayMetrics:
    @pytest.mark.asyncio
    async def test_metrics_tracked(self):
        gw = KingclawGateway()
        agent = StubAgent(AgentRole.PLANNER)
        gw.register_agent(agent)
        session = gw.create_session("test")

        task = Task(description="task", assigned_to=AgentRole.PLANNER)
        await gw.emit_event(
            session.id,
            Event(type=EventType.TASK_CREATED, source=AgentRole.USER, content=task),
        )
        assert session.metrics.tasks_created == 1

        await gw.emit_event(
            session.id,
            Event(
                type=EventType.TASK_UPDATED,
                source=AgentRole.PLANNER,
                content={"status": TaskStatus.COMPLETED, "result": "ok"},
                task_id=task.id,
            ),
        )
        assert session.metrics.tasks_completed == 1

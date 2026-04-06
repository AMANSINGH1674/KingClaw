"""KingClaw Gateway: Control plane with dependency-based dispatch, hooks, and metrics."""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Any, Callable, Optional

from kingclaw.config import GatewayConfig
from kingclaw.errors import SessionNotFoundError
from kingclaw.hooks import HookPhase, HookRegistry
from kingclaw.types import (
    AgentRole,
    Event,
    EventType,
    Session,
    Task,
    TaskStatus,
    ToolCall,
    ToolResult,
    _utc_now,
)

logger = logging.getLogger(__name__)


class RoutingTable:
    def __init__(self) -> None:
        self._routes: dict[tuple[AgentRole, EventType], list[AgentRole]] = {}

    def add_route(
        self, source: AgentRole, event_type: EventType, targets: list[AgentRole]
    ) -> None:
        self._routes[(source, event_type)] = targets

    def get_targets(
        self, source: AgentRole, event_type: EventType
    ) -> list[AgentRole]:
        return self._routes.get((source, event_type), [])


class KingclawGateway:
    def __init__(self, config: Optional[GatewayConfig] = None) -> None:
        self.config = config or GatewayConfig()
        self.agents: dict[AgentRole, Any] = {}
        self.sessions: dict[str, Session] = {}
        self.routing_table = RoutingTable()
        self.tool_registry: dict[str, Callable] = {}
        self.tool_metadata: dict[str, dict[str, Any]] = {}
        self.agent_permissions: dict[AgentRole, set[str]] = {}
        self.hooks = HookRegistry()

        # Completion signals: session_id -> asyncio.Event
        self._completion_events: dict[str, asyncio.Event] = {}

        self._init_routes()

    def _init_routes(self) -> None:
        self.routing_table.add_route(
            AgentRole.USER, EventType.TASK_CREATED, [AgentRole.PLANNER]
        )

    # --- Registration ---

    def register_agent(
        self, agent: Any, allowed_tools: Optional[list[str]] = None
    ) -> None:
        allowed = allowed_tools or []
        self.agents[agent.role] = agent
        self.agent_permissions[agent.role] = set(allowed)
        logger.info(
            f"[Gateway] Registered agent: {agent.name} ({agent.role.value}) "
            f"tools={allowed}"
        )

    def register_tool(
        self,
        name: str,
        func: Callable,
        *,
        concurrent_safe: bool = True,
        timeout_seconds: float = 30.0,
    ) -> None:
        self.tool_registry[name] = func
        self.tool_metadata[name] = {
            "concurrent_safe": concurrent_safe,
            "timeout_seconds": timeout_seconds,
        }
        logger.info(f"[Gateway] Registered tool: {name}")

    # --- Session Lifecycle ---

    def create_session(self, user_goal: str) -> Session:
        import uuid

        session_id = str(uuid.uuid4())
        session = Session(id=session_id, user_goal=user_goal)
        self.sessions[session_id] = session
        self._completion_events[session_id] = asyncio.Event()
        logger.info(f"[Gateway] Created session {session_id}")
        return session

    def get_session(self, session_id: str) -> Session:
        session = self.sessions.get(session_id)
        if not session:
            raise SessionNotFoundError(session_id)
        return session

    async def wait_for_completion(
        self, session_id: str, timeout: Optional[float] = None
    ) -> Session:
        """Block until all tasks in the session are terminal (completed/failed/cancelled)."""
        effective_timeout = timeout or self.config.session_timeout_seconds
        evt = self._completion_events.get(session_id)
        if not evt:
            raise SessionNotFoundError(session_id)
        try:
            await asyncio.wait_for(evt.wait(), timeout=effective_timeout)
        except asyncio.TimeoutError:
            logger.warning(f"[Gateway] Session {session_id} timed out after {effective_timeout}s")
        return self.get_session(session_id)

    # --- Event Loop ---

    async def emit_event(self, session_id: str, event: Event) -> None:
        session = self.get_session(session_id)
        session.events.append(event)
        logger.info(
            f"[Gateway] Event: {event.type.value} from {event.source.value} | "
            f"Task: {event.task_id or '(none)'}"
        )

        if event.type == EventType.TASK_CREATED:
            await self._handle_new_task(session, event)
        elif event.type == EventType.TASK_UPDATED:
            await self._handle_task_update(session, event)
        elif event.type == EventType.TOOL_CALLED:
            await self._handle_tool_call(session, event)
        elif event.type == EventType.ERROR:
            logger.error(f"[Gateway] Error reported: {event.content}")

    # --- Task Handling ---

    async def _handle_new_task(self, session: Session, event: Event) -> None:
        try:
            task_data = event.content
            task = task_data if isinstance(task_data, Task) else Task(**task_data)

            session.tasks[task.id] = task
            session.metrics.tasks_created += 1
            logger.info(
                f"[Gateway] Scheduled task {task.id[:8]}...: "
                f"{task.description} -> {task.assigned_to}"
            )

            if task.assigned_to:
                if self._dependencies_met(session, task):
                    await self._dispatch_task(session, task)
                else:
                    task.status = TaskStatus.BLOCKED
                    logger.info(f"[Gateway] Task {task.id[:8]}... BLOCKED on dependencies")
            else:
                logger.warning(f"[Gateway] Task {task.id[:8]}... has no assignee")

        except Exception as exc:
            logger.error(f"[Gateway] Failed to schedule task: {exc}")

    async def _handle_task_update(self, session: Session, event: Event) -> None:
        task_id = event.task_id
        if not task_id or task_id not in session.tasks:
            return

        task = session.tasks[task_id]
        content = event.content if isinstance(event.content, dict) else {}

        new_status = content.get("status")
        if new_status:
            task.status = new_status
            task.updated_at = _utc_now()

        if "result" in content:
            task.result = content["result"]

        if task.status == TaskStatus.COMPLETED:
            session.metrics.tasks_completed += 1
            logger.info(f"[Gateway] Task {task.id[:8]}... COMPLETED")
            await self._check_unblocked_tasks(session)
            self._check_session_completion(session)

        elif task.status == TaskStatus.FAILED:
            session.metrics.tasks_failed += 1
            logger.error(f"[Gateway] Task {task.id[:8]}... FAILED")
            if task.retry_count < task.max_retries:
                await self._retry_task(session, task)
            else:
                self._check_session_completion(session)

    # --- Dependency Resolution ---

    def _dependencies_met(self, session: Session, task: Task) -> bool:
        for dep_id in task.dependencies:
            dep = session.tasks.get(dep_id)
            if not dep or dep.status != TaskStatus.COMPLETED:
                return False
        return True

    async def _check_unblocked_tasks(self, session: Session) -> None:
        """After a task completes, dispatch any tasks whose dependencies are now met."""
        for task in list(session.tasks.values()):
            if task.status in (TaskStatus.PENDING, TaskStatus.BLOCKED):
                if task.assigned_to and self._dependencies_met(session, task):
                    await self._dispatch_task(session, task)

    def _check_session_completion(self, session: Session) -> None:
        """Signal completion if all tasks are terminal."""
        terminal = {TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.CANCELLED}
        all_done = all(t.status in terminal for t in session.tasks.values())
        if all_done and session.tasks:
            evt = self._completion_events.get(session.id)
            if evt and not evt.is_set():
                logger.info(f"[Gateway] Session {session.id[:8]}... ALL TASKS DONE")
                evt.set()

    # --- Task Dispatch ---

    async def _dispatch_task(self, session: Session, task: Task) -> None:
        if not task.assigned_to:
            logger.error("[Gateway] Task has no assignee for dispatch")
            return
        agent = self.agents.get(task.assigned_to)
        if not agent:
            logger.error(f"[Gateway] Agent {task.assigned_to} not registered")
            return

        task.status = TaskStatus.IN_PROGRESS
        task.updated_at = _utc_now()

        # Run pre-dispatch hooks
        if self.config.enable_hooks:
            await self.hooks.run(
                HookPhase.PRE_DISPATCH,
                session,
                {"task": task, "agent_role": task.assigned_to},
            )

        try:
            await agent.handle_task(session, task)
        except Exception as exc:
            logger.error(f"[Gateway] Agent {agent.role.value} failed: {exc}")
            fail_event = Event(
                type=EventType.ERROR,
                source=agent.role,
                content=str(exc),
                task_id=task.id,
            )
            await self.emit_event(session.id, fail_event)

        # Run post-dispatch hooks
        if self.config.enable_hooks:
            await self.hooks.run(
                HookPhase.POST_DISPATCH,
                session,
                {"task": task, "agent_role": task.assigned_to},
            )

    # --- Retry ---

    async def _retry_task(self, session: Session, task: Task) -> None:
        task.retry_count += 1
        session.metrics.retries += 1
        delay = min(
            self.config.retry.base_delay_seconds
            * (self.config.retry.exponential_base ** (task.retry_count - 1)),
            self.config.retry.max_delay_seconds,
        )
        logger.info(
            f"[Gateway] Retrying task {task.id[:8]}... "
            f"(attempt {task.retry_count}/{task.max_retries}) after {delay:.1f}s"
        )
        await asyncio.sleep(delay)
        task.status = TaskStatus.PENDING
        await self._dispatch_task(session, task)

    # --- Tool Execution ---

    async def _handle_tool_call(self, session: Session, event: Event) -> None:
        tool_call_data = event.content
        tool_call = (
            tool_call_data
            if isinstance(tool_call_data, ToolCall)
            else ToolCall(**tool_call_data)
        )

        session.metrics.tool_calls += 1

        # Run pre-tool hooks
        if self.config.enable_hooks:
            hook_ctx = await self.hooks.run(
                HookPhase.PRE_TOOL,
                session,
                {"tool_call": tool_call, "agent": event.source},
            )
            if hook_ctx.get("block"):
                logger.warning(f"[Gateway] Tool call blocked by hook: {tool_call.tool_name}")
                result = ToolResult(
                    call_id=tool_call.id,
                    output="Blocked by pre-tool hook",
                    status="error",
                )
                await self._emit_tool_result(session, tool_call, result, event.source)
                return

        # Permission check
        allowed_tools = self.agent_permissions.get(event.source, set())
        if tool_call.tool_name not in allowed_tools:
            session.metrics.tool_errors += 1
            logger.error(
                f"[Gateway] SECURITY: {event.source.value} unauthorized for "
                f"'{tool_call.tool_name}'"
            )
            result = ToolResult(
                call_id=tool_call.id,
                output="Permission denied: unauthorized tool",
                status="error",
            )
            await self._emit_tool_result(session, tool_call, result, event.source)
            return

        # Execute
        tool_func = self.tool_registry.get(tool_call.tool_name)
        if not tool_func:
            session.metrics.tool_errors += 1
            result = ToolResult(
                call_id=tool_call.id,
                output=f"Tool '{tool_call.tool_name}' not found",
                status="error",
            )
            await self._emit_tool_result(session, tool_call, result, event.source)
            return

        meta = self.tool_metadata.get(tool_call.tool_name, {})
        timeout = meta.get("timeout_seconds", 30.0)

        start = time.monotonic()
        try:
            logger.info(
                f"[Gateway] Executing tool: {tool_call.tool_name} "
                f"args={tool_call.arguments}"
            )
            output = await asyncio.wait_for(
                tool_func(**tool_call.arguments), timeout=timeout
            )
            duration_ms = (time.monotonic() - start) * 1000
            result = ToolResult(
                call_id=tool_call.id,
                output=output,
                status="success",
                duration_ms=duration_ms,
            )
            session.metrics.total_tool_duration_ms += duration_ms
        except asyncio.TimeoutError:
            session.metrics.tool_errors += 1
            duration_ms = (time.monotonic() - start) * 1000
            result = ToolResult(
                call_id=tool_call.id,
                output=f"Tool '{tool_call.tool_name}' timed out after {timeout}s",
                status="error",
                duration_ms=duration_ms,
            )
        except Exception as exc:
            session.metrics.tool_errors += 1
            duration_ms = (time.monotonic() - start) * 1000
            logger.error(f"[Gateway] Tool execution failed: {exc}")
            result = ToolResult(
                call_id=tool_call.id,
                output=str(exc),
                status="error",
                duration_ms=duration_ms,
            )

        # Post-tool hooks
        if self.config.enable_hooks:
            await self.hooks.run(
                HookPhase.POST_TOOL,
                session,
                {"tool_call": tool_call, "result": result},
            )

        await self._emit_tool_result(session, tool_call, result, event.source)

    async def _emit_tool_result(
        self,
        session: Session,
        tool_call: ToolCall,
        result: ToolResult,
        source_agent: AgentRole,
    ) -> None:
        result_event = Event(
            type=EventType.TOOL_RESULT,
            source=AgentRole.SYSTEM,
            content=result,
            task_id=tool_call.task_id,
        )
        await self.emit_event(session.id, result_event)

        agent = self.agents.get(source_agent)
        if agent:
            await agent.handle_tool_result(session, tool_call, result)

    # --- Session Entry Point ---

    async def run_session(self, user_goal: str) -> Session:
        session = self.create_session(user_goal)

        init_task = Task(
            description=user_goal,
            assigned_to=AgentRole.PLANNER,
            status=TaskStatus.PENDING,
        )

        event = Event(
            type=EventType.TASK_CREATED,
            source=AgentRole.USER,
            content=init_task,
        )

        await self.emit_event(session.id, event)
        return session

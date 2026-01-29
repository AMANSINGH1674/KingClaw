import asyncio
import logging
from typing import Dict, List, Optional, Callable, Awaitable, Set, Any
from kingclaw.types import (
    Session, Event, EventType, Task, TaskStatus, AgentRole, 
    ToolCall, ToolResult
)
from datetime import datetime
import uuid

logger = logging.getLogger(__name__)

# Type definition for a route handler
# A handler takes (session, event) and returns a list of new Tasks or Events
RouteHandler = Callable[[Session, Event], Awaitable[None]]

class RoutingTable:
    def __init__(self):
        # Map (Source Role, Event Type) -> List[Target Role]
        # But actually, we want to map to a handler logic that might create tasks
        self._routes: Dict[tuple[AgentRole, EventType], List[AgentRole]] = {}

    def add_route(self, source: AgentRole, event_type: EventType, targets: List[AgentRole]):
        self._routes[(source, event_type)] = targets

    def get_targets(self, source: AgentRole, event_type: EventType) -> List[AgentRole]:
        return self._routes.get((source, event_type), [])

class KingclawGateway:
    def __init__(self):
        self.agents: Dict[AgentRole, Any] = {} # Typed as Any to avoid circular import for now
        self.sessions: Dict[str, Session] = {}
        self.routing_table = RoutingTable()
        self.tool_registry: Dict[str, Callable] = {} # Map tool_name -> implementation
        self.agent_permissions: Dict[AgentRole, Set[str]] = {} # Map role -> allowed tool names
        
        # Initialize default routes
        self._init_routes()

    def _init_routes(self):
        # 1. User Task -> Planner
        self.routing_table.add_route(AgentRole.USER, EventType.TASK_CREATED, [AgentRole.PLANNER])
        
        # 2. Planner Task Created -> Assigned Agent (Handled by task assignment logic, not generic event routing)
        # However, we can use event routing for observability or side effects.
        
        # 3. Task Completed (by anyone) -> Planner (to update plan/check next steps)
        # self.routing_table.add_route(AgentRole.ANY, EventType.TASK_UPDATED, [AgentRole.PLANNER]) 
        # (Logic will be handled in _handle_task_update)

    def register_agent(self, agent: Any, allowed_tools: List[str] = []):
        """Registers an agent with the gateway."""
        self.agents[agent.role] = agent
        self.agent_permissions[agent.role] = set(allowed_tools)
        logger.info(f"[Gateway] Registered agent: {agent.name} ({agent.role}) with tools: {allowed_tools}")

    def register_tool(self, name: str, func: Callable):
        self.tool_registry[name] = func
        logger.info(f"[Gateway] Registered tool: {name}")

    def create_session(self, user_goal: str) -> Session:
        session_id = str(uuid.uuid4())
        session = Session(id=session_id, user_goal=user_goal)
        self.sessions[session_id] = session
        logger.info(f"[Gateway] Created session {session_id}")
        return session

    def get_session(self, session_id: str) -> Optional[Session]:
        return self.sessions.get(session_id)

    async def emit_event(self, session_id: str, event: Event):
        """
        Core Event Loop Entry Point.
        1. Log Event
        2. Store Event in Session
        3. Route Event
        """
        session = self.get_session(session_id)
        if not session:
            logger.error(f"[Gateway] Session {session_id} not found")
            return

        session.events.append(event)
        logger.info(f"[Gateway] Event: {event.type} from {event.source} | Task: {event.task_id}")

        # Handle specific event types
        if event.type == EventType.TASK_CREATED:
            await self._handle_new_task(session, event)
        elif event.type == EventType.TASK_UPDATED:
            await self._handle_task_update(session, event)
        elif event.type == EventType.TOOL_CALLED:
            await self._handle_tool_call(session, event)
        elif event.type == EventType.ERROR:
            logger.error(f"[Gateway] Error reported: {event.content}")

        # Generic Routing (if needed for other agents to observe)
        targets = self.routing_table.get_targets(event.source, event.type)
        for target in targets:
            # Dispatch to other agents if they subscribe to this event
            # For now, most logic is Task-driven, so strict event routing is minimal
            pass

    async def _handle_new_task(self, session: Session, event: Event):
        """
        When a TASK_CREATED event occurs:
        1. Parse the Task from event content
        2. Add to session.tasks
        3. Dispatch to assigned agent
        """
        try:
            task_data = event.content
            # If content is already a Task object, use it, else dict
            if isinstance(task_data, Task):
                task = task_data
            else:
                task = Task(**task_data)
            
            session.tasks[task.id] = task
            logger.info(f"[Gateway] Scheduled Task {task.id}: {task.description} -> {task.assigned_to}")

            if task.assigned_to:
                await self._dispatch_task_to_agent(session, task)
            else:
                logger.warning(f"[Gateway] Task {task.id} has no assignee.")

        except Exception as e:
            logger.error(f"[Gateway] Failed to schedule task: {e}")

    async def _handle_task_update(self, session: Session, event: Event):
        """
        When a task is updated (e.g. completed), check for dependencies or next steps.
        """
        task_id = event.task_id
        if not task_id or task_id not in session.tasks:
            return

        task = session.tasks[task_id]
        new_status = event.content.get("status") if isinstance(event.content, dict) else None
        
        if new_status:
            task.status = new_status
            task.updated_at = datetime.now()
        
        if "result" in event.content:
            task.result = event.content["result"]
        
        if task.status == TaskStatus.COMPLETED:
            logger.info(f"[Gateway] Task {task.id} COMPLETED.")
            # Notify Planner or check for dependent tasks?
            # In a robust system, the Planner might subscribe to this.
            # For now, let's assume the Planner checks status periodically or is triggered.
            pass

    async def _dispatch_task_to_agent(self, session: Session, task: Task):
        agent = self.agents.get(task.assigned_to)
        if not agent:
            logger.error(f"[Gateway] Agent {task.assigned_to} not found.")
            return

        # Update status
        task.status = TaskStatus.IN_PROGRESS
        
        # Async call to agent
        try:
            # We don't await the result directly in the event loop if we want parallelism,
            # but for safety/simplicity in this stage, we await.
            # The agent should return an Event (e.g. TASK_UPDATED, TOOL_CALLED)
            await agent.handle_task(session, task)
        except Exception as e:
            logger.error(f"[Gateway] Agent {agent.role} failed to handle task: {e}")
            fail_event = Event(
                type=EventType.ERROR,
                source=agent.role,
                content=str(e),
                task_id=task.id
            )
            await self.emit_event(session.id, fail_event)

    async def _handle_tool_call(self, session: Session, event: Event):
        """
        Intercepts TOOL_CALLED, validates permission, executes, and emits TOOL_RESULT.
        """
        tool_call_data = event.content
        if isinstance(tool_call_data, ToolCall):
            tool_call = tool_call_data
        else:
            tool_call = ToolCall(**tool_call_data)

        # 1. Permission Check
        allowed_tools = self.agent_permissions.get(event.source, set())
        if tool_call.tool_name not in allowed_tools:
            logger.error(f"[Gateway] SECURITY ALERT: Agent {event.source} tried to call unauthorized tool '{tool_call.tool_name}'")
            # Emit error result
            result = ToolResult(
                call_id=tool_call.id,
                output="Permission Denied: Unauthorized tool.",
                status="error"
            )
        else:
            # 2. Execution
            tool_func = self.tool_registry.get(tool_call.tool_name)
            if not tool_func:
                result = ToolResult(
                    call_id=tool_call.id,
                    output=f"Tool {tool_call.tool_name} not found.",
                    status="error"
                )
            else:
                try:
                    logger.info(f"[Gateway] Executing Tool: {tool_call.tool_name} Args: {tool_call.arguments}")
                    output = await tool_func(**tool_call.arguments)
                    result = ToolResult(
                        call_id=tool_call.id,
                        output=output,
                        status="success"
                    )
                except Exception as e:
                    logger.error(f"[Gateway] Tool Execution Failed: {e}")
                    result = ToolResult(
                        call_id=tool_call.id,
                        output=str(e),
                        status="error"
                    )

        # 3. Emit Result Event
        result_event = Event(
            type=EventType.TOOL_RESULT,
            source=AgentRole.SYSTEM,
            content=result,
            task_id=tool_call.task_id
        )
        await self.emit_event(session.id, result_event)
        
        # 4. Notify Agent that result is ready (Callback)
        # We need to call the agent back with the result so it can continue execution
        agent = self.agents.get(event.source)
        if agent:
             await agent.handle_tool_result(session, tool_call, result)


    async def run_session(self, user_goal: str):
        session = self.create_session(user_goal)
        
        # Create Initial Task
        init_task = Task(
            description=user_goal,
            assigned_to=AgentRole.PLANNER,
            status=TaskStatus.PENDING
        )
        
        event = Event(
            type=EventType.TASK_CREATED,
            source=AgentRole.USER,
            content=init_task
        )
        
        await self.emit_event(session.id, event)
        return session

"""Pre/post hook system for tool execution and task lifecycle."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from enum import Enum
from typing import Any, Awaitable, Callable, Optional

from kingclaw.types import Session

logger = logging.getLogger(__name__)


class HookPhase(str, Enum):
    PRE_TOOL = "pre_tool"
    POST_TOOL = "post_tool"
    PRE_DISPATCH = "pre_dispatch"
    POST_DISPATCH = "post_dispatch"
    ON_ERROR = "on_error"
    ON_SESSION_COMPLETE = "on_session_complete"


# Hook signature: (session, context_dict) -> Optional[dict to merge into context]
HookFn = Callable[[Session, dict[str, Any]], Awaitable[Optional[dict[str, Any]]]]


@dataclass
class Hook:
    phase: HookPhase
    name: str
    fn: HookFn
    priority: int = 0  # lower = runs first


class HookRegistry:
    """Manages ordered hooks for each lifecycle phase."""

    def __init__(self) -> None:
        self._hooks: dict[HookPhase, list[Hook]] = {phase: [] for phase in HookPhase}

    def register(self, hook: Hook) -> None:
        self._hooks[hook.phase].append(hook)
        self._hooks[hook.phase].sort(key=lambda h: h.priority)
        logger.debug(f"Registered hook '{hook.name}' for phase {hook.phase}")

    async def run(self, phase: HookPhase, session: Session, context: dict[str, Any]) -> dict[str, Any]:
        """Execute all hooks for a phase in priority order.

        Each hook may return a dict that gets merged into the context.
        If a hook raises, it is logged and skipped (fail-open).
        """
        merged = dict(context)
        for hook in self._hooks[phase]:
            try:
                result = await hook.fn(session, merged)
                if result:
                    merged.update(result)
            except Exception as exc:
                logger.warning(f"Hook '{hook.name}' ({phase}) failed: {exc}")
        return merged

    def clear(self) -> None:
        for phase in self._hooks:
            self._hooks[phase].clear()

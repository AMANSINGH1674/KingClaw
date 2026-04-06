"""Tests for the hook system."""

import pytest

from kingclaw.hooks import Hook, HookPhase, HookRegistry
from kingclaw.types import Session


@pytest.fixture
def session():
    return Session(id="test-session", user_goal="test")


@pytest.fixture
def registry():
    return HookRegistry()


class TestHookRegistry:
    @pytest.mark.asyncio
    async def test_register_and_run(self, registry, session):
        called = []

        async def my_hook(sess, ctx):
            called.append("ran")
            return {"extra": True}

        registry.register(Hook(phase=HookPhase.PRE_TOOL, name="test", fn=my_hook))
        result = await registry.run(HookPhase.PRE_TOOL, session, {"initial": True})
        assert called == ["ran"]
        assert result["initial"] is True
        assert result["extra"] is True

    @pytest.mark.asyncio
    async def test_priority_order(self, registry, session):
        order = []

        async def hook_a(sess, ctx):
            order.append("a")

        async def hook_b(sess, ctx):
            order.append("b")

        registry.register(Hook(phase=HookPhase.PRE_TOOL, name="b", fn=hook_b, priority=10))
        registry.register(Hook(phase=HookPhase.PRE_TOOL, name="a", fn=hook_a, priority=1))
        await registry.run(HookPhase.PRE_TOOL, session, {})
        assert order == ["a", "b"]

    @pytest.mark.asyncio
    async def test_fail_open(self, registry, session):
        """Hooks that raise are logged and skipped, not propagated."""

        async def bad_hook(sess, ctx):
            raise ValueError("boom")

        async def good_hook(sess, ctx):
            return {"ok": True}

        registry.register(Hook(phase=HookPhase.PRE_TOOL, name="bad", fn=bad_hook, priority=0))
        registry.register(Hook(phase=HookPhase.PRE_TOOL, name="good", fn=good_hook, priority=1))
        result = await registry.run(HookPhase.PRE_TOOL, session, {})
        assert result["ok"] is True

    @pytest.mark.asyncio
    async def test_empty_phase(self, registry, session):
        result = await registry.run(HookPhase.POST_TOOL, session, {"key": "val"})
        assert result == {"key": "val"}

    def test_clear(self, registry):
        async def noop(s, c):
            pass

        registry.register(Hook(phase=HookPhase.PRE_TOOL, name="x", fn=noop))
        registry.clear()
        # No hooks should remain
        assert all(len(hooks) == 0 for hooks in registry._hooks.values())

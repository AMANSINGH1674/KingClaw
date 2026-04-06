"""Tests for web tools."""

import pytest

from kingclaw.tools.web import TOOL_METADATA, browser_tool, search_tool


class TestSearchTool:
    @pytest.mark.asyncio
    async def test_returns_results(self):
        results = await search_tool("test query", num_results=3)
        assert len(results) == 3
        assert all("url" in r for r in results)
        assert all("title" in r for r in results)

    @pytest.mark.asyncio
    async def test_default_num_results(self):
        results = await search_tool("test")
        assert len(results) == 5


class TestBrowserTool:
    @pytest.mark.asyncio
    async def test_returns_content(self):
        result = await browser_tool("https://example.com")
        assert result["url"] == "https://example.com"
        assert "content" in result
        assert result["status"] == 200


class TestToolMetadata:
    def test_search_registered(self):
        assert "search" in TOOL_METADATA
        assert TOOL_METADATA["search"]["concurrent_safe"] is True

    def test_browser_registered(self):
        assert "browser" in TOOL_METADATA
        assert callable(TOOL_METADATA["browser"]["func"])

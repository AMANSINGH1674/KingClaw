"""Web tools: search and browser (async, mock implementations)."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

logger = logging.getLogger(__name__)


async def search_tool(query: str, num_results: int = 5) -> list[dict[str, str]]:
    """Simulate a web search. Replace with real API (SerpAPI, Brave, etc.)."""
    logger.info(f"[Tool:Search] Searching for: {query}")
    await asyncio.sleep(0.5)

    return [
        {
            "url": f"https://example.com/result_{i}",
            "title": f"Result {i} for {query}",
            "snippet": f"This is a snippet for result {i}...",
        }
        for i in range(num_results)
    ]


async def browser_tool(url: str) -> dict[str, Any]:
    """Simulate browsing a web page. Replace with Playwright."""
    logger.info(f"[Tool:Browser] Visiting: {url}")
    await asyncio.sleep(0.3)

    return {
        "url": url,
        "content": (
            f"Full content of the page at {url}. "
            "This page contains detailed information about the topic..."
        ),
        "status": 200,
    }


# Tool metadata for the gateway's concurrency classifier
TOOL_METADATA: dict[str, dict[str, Any]] = {
    "search": {
        "func": search_tool,
        "concurrent_safe": True,
        "timeout_seconds": 30.0,
        "description": "Web search returning candidate URLs",
    },
    "browser": {
        "func": browser_tool,
        "concurrent_safe": True,
        "timeout_seconds": 30.0,
        "description": "Fetch and return page content for a URL",
    },
}

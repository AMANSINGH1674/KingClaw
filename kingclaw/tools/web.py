import asyncio
from typing import List, Dict, Any

async def search_tool(query: str, num_results: int = 5) -> List[Dict[str, str]]:
    """
    Simulates a web search.
    """
    print(f"[Tool:Search] Searching for: {query}")
    await asyncio.sleep(1) # Simulate network delay
    
    # Mock results
    return [
        {"url": f"https://example.com/result_{i}", "title": f"Result {i} for {query}", "snippet": f"This is a snippet for result {i}..."}
        for i in range(num_results)
    ]

async def browser_tool(url: str) -> Dict[str, str]:
    """
    Simulates browsing a web page.
    """
    print(f"[Tool:Browser] Visiting: {url}")
    await asyncio.sleep(1) # Simulate network delay
    
    return {
        "url": url,
        "content": f"Full content of the page at {url}. This page contains detailed information about the topic...",
        "status": 200
    }

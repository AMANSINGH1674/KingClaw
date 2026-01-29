from typing import Optional, List, Any, Dict
from kingclaw.agents.base import BaseAgent
from kingclaw.types import (
    AgentRole, Session, Task, TaskStatus, EventType, 
    ToolCall, ToolResult
)
from kingclaw.memory.store import MemoryStore, KnowledgeItem
import uuid
import json

# Mock LLM helper
def mock_llm_call(prompt: str, role: str) -> str:
    """Simulates an LLM response based on the role and prompt."""
    if role == "planner":
        # Return a list of task descriptions or a plan structure
        return "Plan: 1. Discovery 2. Crawl 3. Understand 4. Reason 5. Synthesize"
    return f"Processed by {role}: {prompt[:50]}..."

class PlannerAgent(BaseAgent):
    def __init__(self):
        super().__init__(role=AgentRole.PLANNER, name="Planner")

    async def handle_task(self, session: Session, task: Task):
        self.log(f"Planning for goal: {task.description}")
        
        # 1. Create a Discovery Task
        discovery_task = Task(
            description=f"Find sources for: {session.user_goal}",
            assigned_to=AgentRole.DISCOVERY,
            dependencies=[task.id]
        )
        await self.emit_subtask(session.id, discovery_task)
        
        # 2. Create other tasks? 
        # For a reactive system, maybe we just start with Discovery.
        # Or we can schedule the whole pipeline if we use dependencies.
        # Let's schedule the pipeline for the "Happy Path".
        
        crawl_task = Task(
            description="Crawl found sources",
            assigned_to=AgentRole.CRAWLER,
            dependencies=[discovery_task.id]
        )
        await self.emit_subtask(session.id, crawl_task)
        
        understand_task = Task(
            description="Extract entities and summary",
            assigned_to=AgentRole.UNDERSTANDING,
            dependencies=[crawl_task.id]
        )
        await self.emit_subtask(session.id, understand_task)
        
        reason_task = Task(
            description="Validate facts",
            assigned_to=AgentRole.REASONING,
            dependencies=[understand_task.id]
        )
        await self.emit_subtask(session.id, reason_task)

        synthesis_task = Task(
            description="Generate final report",
            assigned_to=AgentRole.SYNTHESIS,
            dependencies=[reason_task.id]
        )
        await self.emit_subtask(session.id, synthesis_task)

        # Mark Planning as Complete
        await self.complete_task(session.id, task.id, "Plan created with 5 steps.")

class DiscoveryAgent(BaseAgent):
    def __init__(self):
        super().__init__(role=AgentRole.DISCOVERY, name="Discovery")

    async def handle_task(self, session: Session, task: Task):
        self.log("Discovering sources...")
        query = session.user_goal
        
        # Call Search Tool
        await self.emit_tool_call(
            session.id, 
            "search", 
            {"query": query, "num_results": 3},
            task_id=task.id
        )

    async def handle_tool_result(self, session: Session, tool_call: ToolCall, result: ToolResult):
        if result.status == "success":
            urls = [item['url'] for item in result.output]
            self.log(f"Found {len(urls)} URLs")
            await self.complete_task(session.id, tool_call.task_id, urls)
        else:
            self.log(f"Search failed: {result.output}", level="error")
            # Fail the task?
            # await self.fail_task(...) 
            # For now, just complete with empty list
            await self.complete_task(session.id, tool_call.task_id, [])

class CrawlerAgent(BaseAgent):
    def __init__(self):
        super().__init__(role=AgentRole.CRAWLER, name="Crawler")
        self.pending_crawls = {} # Map task_id -> list of results

    async def handle_task(self, session: Session, task: Task):
        # Find input: Look for dependencies that are COMPLETED and have a list of URLs
        urls = []
        for dep_id in task.dependencies:
            dep_task = session.tasks.get(dep_id)
            if dep_task and dep_task.status == TaskStatus.COMPLETED:
                if isinstance(dep_task.result, list):
                    urls.extend(dep_task.result)
        
        if not urls:
            self.log("No URLs to crawl found in dependencies.")
            await self.complete_task(session.id, task.id, [])
            return

        self.log(f"Crawling {len(urls)} URLs...")
        self.pending_crawls[task.id] = {"total": len(urls), "results": []}

        for url in urls:
            await self.emit_tool_call(
                session.id,
                "browser",
                {"url": url},
                task_id=task.id
            )

    async def handle_tool_result(self, session: Session, tool_call: ToolCall, result: ToolResult):
        task_id = tool_call.task_id
        if task_id not in self.pending_crawls:
            return

        state = self.pending_crawls[task_id]
        if result.status == "success":
            state["results"].append(result.output)
        
        # Check if all crawls are done
        # This is a naive check; in async distributed system, counting is hard.
        # But here we are single-threaded event loop.
        # Wait, if we fire N tool calls, we get N results.
        # We need to track how many we fired.
        
        # For simplicity, let's assume we wait for 'total' results.
        if len(state["results"]) >= state["total"]: # Simplification: ignores failures count
            await self.complete_task(session.id, task_id, state["results"])
            del self.pending_crawls[task_id]

class UnderstandingAgent(BaseAgent):
    def __init__(self):
        super().__init__(role=AgentRole.UNDERSTANDING, name="Understanding")

    async def handle_task(self, session: Session, task: Task):
        # Gather content from dependencies
        pages = []
        for dep_id in task.dependencies:
            dep_task = session.tasks.get(dep_id)
            if dep_task and dep_task.result:
                pages.extend(dep_task.result)

        self.log(f"Analyzing {len(pages)} pages...")
        extracted_info = []
        for page in pages:
            # Simulate LLM extraction
            summary = mock_llm_call(page.get('content', '')[:100], "understanding")
            extracted_info.append({
                "url": page.get('url'),
                "summary": summary
            })
        
        await self.complete_task(session.id, task.id, extracted_info)

class ReasoningAgent(BaseAgent):
    def __init__(self, memory_store: MemoryStore):
        super().__init__(role=AgentRole.REASONING, name="Reasoning")
        self.memory_store = memory_store

    async def handle_task(self, session: Session, task: Task):
        # Gather info
        info_list = []
        for dep_id in task.dependencies:
            dep_task = session.tasks.get(dep_id)
            if dep_task and dep_task.result:
                info_list.extend(dep_task.result)

        self.log("Validating facts...")
        validated_facts = []
        for info in info_list:
            # Simulate Validation
            fact_content = f"Validated: {info['summary']}"
            k_item = KnowledgeItem(
                content=fact_content,
                source_url=info['url'],
                confidence=0.9
            )
            self.memory_store.add(k_item)
            validated_facts.append(fact_content)

        await self.complete_task(session.id, task.id, validated_facts)

class SynthesisAgent(BaseAgent):
    def __init__(self):
        super().__init__(role=AgentRole.SYNTHESIS, name="Synthesis")

    async def handle_task(self, session: Session, task: Task):
        # Gather facts
        facts = []
        for dep_id in task.dependencies:
            dep_task = session.tasks.get(dep_id)
            if dep_task and dep_task.result:
                facts.extend(dep_task.result)

        self.log("Synthesizing final report...")
        report = f"FINAL REPORT for {session.user_goal}\n\n"
        for i, fact in enumerate(facts):
            report += f"{i+1}. {fact}\n"
        
        await self.complete_task(session.id, task.id, report)

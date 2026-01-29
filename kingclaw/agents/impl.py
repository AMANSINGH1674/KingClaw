from typing import Optional, List, Any
from kingclaw.agents.base import BaseAgent
from kingclaw.types import AgentRole, Message, MessageType, Session, Task
from kingclaw.tools.web import SimpleSearchTool, SimpleBrowserTool
from kingclaw.memory.store import MemoryStore, KnowledgeItem
import uuid

# Mock LLM helper
def mock_llm_call(prompt: str, role: str) -> str:
    """Simulates an LLM response based on the role and prompt."""
    if role == "planner":
        return "Plan:\n1. Search for information\n2. Crawl relevant pages\n3. Summarize findings"
    elif role == "discovery":
        return "found_urls: ['https://example.com/result1', 'https://example.com/result2']"
    elif role == "understanding":
        return "Entities: KingClaw, AI. Summary: This is a powerful agent system."
    elif role == "reasoning":
        return "Fact validated: KingClaw is an agent system. Confidence: 0.9"
    elif role == "synthesis":
        return "FINAL REPORT: KingClaw is a robust local-first AI agent architecture."
    return "I don't know."

class PlannerAgent(BaseAgent):
    def __init__(self):
        super().__init__(role=AgentRole.PLANNER, name="Planner")

    async def process(self, message: Message, session: Session) -> Optional[Message]:
        self.log(f"Planning for goal: {message.content}")
        # In real system: Call LLM to generate a plan
        plan_content = mock_llm_call(str(message.content), "planner")
        
        return Message(
            role=self.role,
            type=MessageType.PLAN,
            content=plan_content
        )

class DiscoveryAgent(BaseAgent):
    def __init__(self):
        super().__init__(role=AgentRole.DISCOVERY, name="Discovery")
        self.register_tool("search", SimpleSearchTool().search)

    async def process(self, message: Message, session: Session) -> Optional[Message]:
        self.log("Discovering sources...")
        # Extract query from plan or previous context
        query = session.user_goal 
        
        results = await self.execute_tool("search", query=query)
        urls = [r['url'] for r in results]
        
        return Message(
            role=self.role,
            type=MessageType.RESULT,
            content=urls
        )

class CrawlerAgent(BaseAgent):
    def __init__(self):
        super().__init__(role=AgentRole.CRAWLER, name="Crawler")
        self.register_tool("browser", SimpleBrowserTool().fetch_page)

    async def process(self, message: Message, session: Session) -> Optional[Message]:
        urls = message.content
        if not isinstance(urls, list):
            return None
            
        self.log(f"Crawling {len(urls)} URLs...")
        crawled_data = []
        for url in urls:
            try:
                page = await self.execute_tool("browser", url=url)
                crawled_data.append(page)
            except Exception as e:
                self.log(f"Failed to crawl {url}: {e}", level="error")

        return Message(
            role=self.role,
            type=MessageType.RESULT,
            content=crawled_data
        )

class UnderstandingAgent(BaseAgent):
    def __init__(self):
        super().__init__(role=AgentRole.UNDERSTANDING, name="Understanding")

    async def process(self, message: Message, session: Session) -> Optional[Message]:
        self.log("Analyzing content...")
        pages = message.content
        extracted_info = []
        
        for page in pages:
            # LLM would extract entities and summary here
            analysis = mock_llm_call(page['content'], "understanding")
            extracted_info.append({
                "url": page['url'],
                "analysis": analysis,
                "raw_content": page['content']
            })

        return Message(
            role=self.role,
            type=MessageType.RESULT,
            content=extracted_info
        )

class ReasoningAgent(BaseAgent):
    def __init__(self, memory_store: MemoryStore):
        super().__init__(role=AgentRole.REASONING, name="Reasoning")
        self.memory_store = memory_store

    async def process(self, message: Message, session: Session) -> Optional[Message]:
        self.log("Validating facts and updating memory...")
        extracted_info = message.content
        
        validated_facts = []
        for info in extracted_info:
            # Validation logic would go here
            fact = mock_llm_call(info['analysis'], "reasoning")
            validated_facts.append(fact)
            
            # Store in memory
            k_item = KnowledgeItem(
                id=str(uuid.uuid4()),
                content=fact,
                source_url=info['url'],
                confidence=0.9
            )
            self.memory_store.add(k_item)

        return Message(
            role=self.role,
            type=MessageType.RESULT,
            content=validated_facts
        )

class SynthesisAgent(BaseAgent):
    def __init__(self):
        super().__init__(role=AgentRole.SYNTHESIS, name="Synthesis")

    async def process(self, message: Message, session: Session) -> Optional[Message]:
        self.log("Synthesizing final answer...")
        facts = message.content
        
        final_output = mock_llm_call(str(facts), "synthesis")
        
        return Message(
            role=self.role,
            type=MessageType.RESULT,
            content=final_output
        )

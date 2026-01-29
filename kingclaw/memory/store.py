from typing import List, Dict, Any, Optional
import logging
from datetime import datetime
from pydantic import BaseModel

logger = logging.getLogger(__name__)

class KnowledgeItem(BaseModel):
    id: str
    content: str
    source_url: str
    confidence: float
    timestamp: datetime = datetime.now()
    metadata: Dict[str, Any] = {}

class MemoryStore:
    def __init__(self):
        self.items: List[KnowledgeItem] = []
        self.vectors: Dict[str, List[float]] = {} # Mock vector store

    def add(self, item: KnowledgeItem):
        self.items.append(item)
        logger.info(f"[Memory] Added knowledge: {item.id}")

    def search(self, query: str, limit: int = 5) -> List[KnowledgeItem]:
        logger.info(f"[Memory] Searching for: {query}")
        # Mock semantic search - just simple keyword matching for now
        results = []
        for item in self.items:
            if query.lower() in item.content.lower():
                results.append(item)
        return results[:limit]

    def get_all_summaries(self) -> List[str]:
        return [f"{item.content[:50]}..." for item in self.items]

from typing import List, Optional, Dict
from kingclaw.types import KnowledgeItem
import uuid
from datetime import datetime

class VectorStore:
    """
    Abstract base class for vector storage.
    For now, implemented as a simple in-memory list with dummy similarity.
    """
    def __init__(self):
        self.items: List[KnowledgeItem] = []

    def add(self, item: KnowledgeItem):
        self.items.append(item)

    def search(self, query: str, limit: int = 5) -> List[KnowledgeItem]:
        # TODO: Implement real vector search (e.g. using embeddings)
        # For now, simple keyword matching on content
        results = []
        query_terms = query.lower().split()
        for item in self.items:
            score = 0
            content_lower = item.content.lower()
            for term in query_terms:
                if term in content_lower:
                    score += 1
            if score > 0:
                results.append((score, item))
        
        results.sort(key=lambda x: x[0], reverse=True)
        return [r[1] for r in results[:limit]]

class MemoryStore:
    def __init__(self):
        self.vector_store = VectorStore()
        # Map ID -> KnowledgeItem for fast retrieval
        self.knowledge_graph: Dict[str, KnowledgeItem] = {}

    def add(self, item: KnowledgeItem):
        """
        Append-only addition.
        If this item supersedes another, we update the old one's metadata?
        No, we just add the new one. The old one remains.
        """
        if not item.id:
            item.id = str(uuid.uuid4())
        
        # Check for conflicts/supersedes
        if item.supersedes:
            old_item = self.knowledge_graph.get(item.supersedes)
            if old_item:
                # We don't mutate content, but maybe we mark it as outdated in metadata?
                # Or we just rely on the new item existing.
                # Let's add a metadata flag to the old item if we strictly want append-only log 
                # but allow metadata updates for query efficiency.
                # Strictly append-only means NO updates.
                # So we just store the new item. Queries should prefer newer items.
                pass

        self.knowledge_graph[item.id] = item
        self.vector_store.add(item)
        
    def get(self, item_id: str) -> Optional[KnowledgeItem]:
        return self.knowledge_graph.get(item_id)

    def search(self, query: str, limit: int = 5) -> List[KnowledgeItem]:
        return self.vector_store.search(query, limit)

    def get_all(self) -> List[KnowledgeItem]:
        return list(self.knowledge_graph.values())

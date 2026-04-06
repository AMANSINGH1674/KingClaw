"""Append-only knowledge store with keyword-based vector search stub."""

from __future__ import annotations

import logging
from typing import Optional

from kingclaw.types import KnowledgeItem, _new_id

logger = logging.getLogger(__name__)


class VectorStore:
    """In-memory vector store with keyword similarity.

    Drop-in replacement target for ChromaDB / FAISS.
    """

    def __init__(self) -> None:
        self._items: list[KnowledgeItem] = []

    @property
    def size(self) -> int:
        return len(self._items)

    def add(self, item: KnowledgeItem) -> None:
        self._items.append(item)

    def search(self, query: str, limit: int = 5) -> list[KnowledgeItem]:
        query_terms = query.lower().split()
        scored: list[tuple[int, KnowledgeItem]] = []
        for item in self._items:
            content_lower = item.content.lower()
            score = sum(1 for term in query_terms if term in content_lower)
            if score > 0:
                scored.append((score, item))
        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [item for _, item in scored[:limit]]

    def clear(self) -> None:
        self._items.clear()


class MemoryStore:
    """Append-only knowledge store with graph index and vector search."""

    def __init__(self) -> None:
        self._vector_store = VectorStore()
        self._knowledge_graph: dict[str, KnowledgeItem] = {}

    @property
    def size(self) -> int:
        return len(self._knowledge_graph)

    def add(self, item: KnowledgeItem) -> KnowledgeItem:
        """Append a knowledge item. Returns the item with guaranteed ID."""
        if not item.id:
            item = item.model_copy(update={"id": _new_id()})

        if item.supersedes and item.supersedes in self._knowledge_graph:
            logger.info(f"Knowledge item {item.id} supersedes {item.supersedes}")

        self._knowledge_graph[item.id] = item
        self._vector_store.add(item)
        logger.debug(f"Added knowledge item {item.id} (total: {self.size})")
        return item

    def get(self, item_id: str) -> Optional[KnowledgeItem]:
        return self._knowledge_graph.get(item_id)

    def search(self, query: str, limit: int = 5) -> list[KnowledgeItem]:
        return self._vector_store.search(query, limit)

    def get_all(self) -> list[KnowledgeItem]:
        return list(self._knowledge_graph.values())

    def get_by_source(self, source_url: str) -> list[KnowledgeItem]:
        """Retrieve all knowledge items from a given source URL."""
        return [
            item
            for item in self._knowledge_graph.values()
            if item.source_url == source_url
        ]

    def clear(self) -> None:
        self._knowledge_graph.clear()
        self._vector_store.clear()

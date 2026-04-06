"""Tests for the MemoryStore and VectorStore."""

from kingclaw.memory.store import MemoryStore, VectorStore
from kingclaw.types import KnowledgeItem


class TestVectorStore:
    def test_add_and_size(self):
        store = VectorStore()
        assert store.size == 0
        store.add(KnowledgeItem(content="hello world"))
        assert store.size == 1

    def test_search_keyword_match(self):
        store = VectorStore()
        store.add(KnowledgeItem(content="solid state battery research"))
        store.add(KnowledgeItem(content="machine learning models"))
        store.add(KnowledgeItem(content="battery energy density"))

        results = store.search("battery")
        assert len(results) == 2
        assert all("battery" in r.content.lower() for r in results)

    def test_search_no_match(self):
        store = VectorStore()
        store.add(KnowledgeItem(content="unrelated content"))
        results = store.search("quantum computing")
        assert results == []

    def test_search_limit(self):
        store = VectorStore()
        for i in range(10):
            store.add(KnowledgeItem(content=f"battery item {i}"))
        results = store.search("battery", limit=3)
        assert len(results) == 3

    def test_clear(self):
        store = VectorStore()
        store.add(KnowledgeItem(content="data"))
        store.clear()
        assert store.size == 0


class TestMemoryStore:
    def test_add_and_get(self):
        store = MemoryStore()
        item = KnowledgeItem(content="fact one", source_url="http://a.com")
        returned = store.add(item)
        assert returned.id == item.id
        assert store.get(item.id) is not None

    def test_size(self):
        store = MemoryStore()
        assert store.size == 0
        store.add(KnowledgeItem(content="a"))
        store.add(KnowledgeItem(content="b"))
        assert store.size == 2

    def test_get_nonexistent(self):
        store = MemoryStore()
        assert store.get("nonexistent") is None

    def test_search(self):
        store = MemoryStore()
        store.add(KnowledgeItem(content="lithium ion advances"))
        store.add(KnowledgeItem(content="solid state battery"))
        results = store.search("battery")
        assert len(results) == 1

    def test_get_all(self):
        store = MemoryStore()
        store.add(KnowledgeItem(content="a"))
        store.add(KnowledgeItem(content="b"))
        assert len(store.get_all()) == 2

    def test_get_by_source(self):
        store = MemoryStore()
        store.add(KnowledgeItem(content="fact1", source_url="http://a.com"))
        store.add(KnowledgeItem(content="fact2", source_url="http://b.com"))
        store.add(KnowledgeItem(content="fact3", source_url="http://a.com"))
        results = store.get_by_source("http://a.com")
        assert len(results) == 2

    def test_supersedes_logged(self):
        store = MemoryStore()
        old = store.add(KnowledgeItem(content="old fact"))
        new = KnowledgeItem(content="new fact", supersedes=old.id)
        store.add(new)
        assert store.size == 2
        assert store.get(old.id) is not None
        assert store.get(new.id) is not None

    def test_clear(self):
        store = MemoryStore()
        store.add(KnowledgeItem(content="data"))
        store.clear()
        assert store.size == 0

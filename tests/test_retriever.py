import numpy as np
import pytest

from app.models.document import Chunk, Document
from app.rag import retriever as retriever_module
from tests.conftest import _vector


def test_retriever_ranks_the_matching_chunk_first(monkeypatch):
    chunks = [Chunk("alpha text", [1]), Chunk("beta text", [2]), Chunk("gamma text", [3])]
    monkeypatch.setattr(retriever_module, "chunk_text", lambda doc: chunks)

    r = retriever_module.build_retreiver("doc-1", Document(title="", author=""))
    results = r.retrieve(_vector("beta text"), top_k=1)

    assert [c.text for c in results] == ["beta text"]
    assert results[0].pages == [2]


def test_second_build_uses_the_cache(monkeypatch):
    monkeypatch.setattr(retriever_module, "chunk_text", lambda doc: [Chunk("a", [1]), Chunk("b", [1])])
    retriever_module.build_retreiver("doc-1", Document(title="", author=""))

    def must_not_run(doc):
        raise AssertionError("chunked again instead of using the cache")

    monkeypatch.setattr(retriever_module, "chunk_text", must_not_run)

    r = retriever_module.build_retreiver("doc-1", Document(title="", author=""))

    assert sorted(c.text for c in r.chunks) == ["a", "b"]


def test_small_document_returns_each_chunk_once(monkeypatch):
    """A 3-chunk document searched with top_k=10 must not repeat chunks."""
    monkeypatch.setattr(retriever_module, "chunk_text", lambda doc: [Chunk(t, [1]) for t in "abc"])
    r = retriever_module.build_retreiver("doc-1", Document(title="", author=""))

    results = r.retrieve(_vector("a"), top_k=10)

    texts = [c.text for c in results]
    assert len(texts) == len(set(texts))


def test_old_string_cache_is_rebuilt_with_page_numbers(monkeypatch):
    """Caches written before citations existed hold plain strings."""
    from app.rag import cache
    import faiss

    cache.save_chunks("doc-1", ["old text"])
    index = faiss.IndexFlatL2(8)
    index.add(np.stack([_vector("old text")]))
    cache.save_index("doc-1", index)
    monkeypatch.setattr(retriever_module, "chunk_text", lambda doc: [Chunk("new text", [4])])

    r = retriever_module.build_retreiver("doc-1", Document(title="", author=""))

    assert r.chunks == [Chunk("new text", [4])]

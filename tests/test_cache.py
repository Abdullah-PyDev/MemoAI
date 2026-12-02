import faiss
import numpy as np
import pytest

from app.models.document import Chunk, Document
from app.rag import cache


def test_reading_a_missing_document_creates_nothing():
    with pytest.raises(FileNotFoundError):
        cache.load_document("missing")
    with pytest.raises(FileNotFoundError):
        cache.load_chunks("missing")

    assert not cache.STORAGE_DIR.exists()


def test_get_document_folder_does_not_create_the_folder():
    folder = cache.get_document_folder("abc")

    assert folder == cache.STORAGE_DIR / "abc"
    assert not folder.exists()


def test_save_and_load_document_roundtrip():
    document = Document(title="T", author="A")

    cache.save_document("doc-1", document)

    assert (cache.STORAGE_DIR / "doc-1" / "document.pkl").exists()
    assert cache.load_document("doc-1") == document


def test_save_and_load_chunks_roundtrip():
    chunks = [Chunk("a", [1]), Chunk("b", [2, 3])]

    cache.save_chunks("doc-1", chunks)

    assert cache.load_chunks("doc-1") == chunks


def test_save_and_read_index_roundtrip():
    index = faiss.IndexFlatL2(4)
    index.add(np.random.rand(3, 4).astype("float32"))

    cache.save_index("doc-1", index)

    assert cache.read_index("doc-1").ntotal == 3

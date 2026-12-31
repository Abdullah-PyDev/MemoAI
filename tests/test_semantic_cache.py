import numpy as np
from unittest.mock import MagicMock
from app.db.db import database
from app.rag import semantic_cache


def _unit_vec(values):
    arr = np.array(values, dtype=np.float32)
    return arr / np.linalg.norm(arr)


def test_store_and_lookup_hit():
    database.store_document("doc-1", "test.pdf", 2, "Sample text")
    emb = _unit_vec([1.0, 0.0, 0.0])
    sources = [{"page": 1, "snippet": "Sample text"}]

    semantic_cache.store(
        document_id="doc-1",
        question="What is this document about?",
        question_embedding=emb,
        answer="It is about sample text.",
        sources=sources,
        characters=1,
    )

    # Slightly perturbed vector with high cosine similarity (> 0.85)
    similar_emb = _unit_vec([0.98, 0.15, 0.0])
    hit = semantic_cache.lookup("doc-1", similar_emb)

    assert hit is not None
    assert hit["answer"] == "It is about sample text."
    assert hit["sources"] == sources
    assert hit["characters"] == 1
    assert hit["similarity"] >= semantic_cache.DEFAULT_SIMILARITY_THRESHOLD


def test_lookup_miss_for_dissimilar_question():
    database.store_document("doc-2", "test.pdf", 1, "Sample text")
    emb = _unit_vec([1.0, 0.0, 0.0])
    semantic_cache.store("doc-2", "Q1", emb, "A1", sources=[], characters=1)

    unrelated_emb = _unit_vec([0.0, 1.0, 0.0])
    assert semantic_cache.lookup("doc-2", unrelated_emb) is None


def test_cache_not_shared_across_documents():
    database.store_document("doc-a", "a.pdf", 1, "Doc A")
    database.store_document("doc-b", "b.pdf", 1, "Doc B")
    emb = _unit_vec([1.0, 0.0, 0.0])

    semantic_cache.store("doc-a", "What is this?", emb, "Answer A", sources=[], characters=1)

    assert semantic_cache.lookup("doc-a", emb) is not None
    assert semantic_cache.lookup("doc-b", emb) is None


def test_ask_pdf_uses_semantic_cache_and_skips_followup(client, monkeypatch):
    database.store_document("doc-int-1", "a.pdf", 1, "Alpha content")
    database.store_document("doc-int-2", "b.pdf", 1, "Beta content")

    conv1 = database.create_conversation("Conv 1")
    database.set_active_document(conv1, "doc-int-1")

    conv2 = database.create_conversation("Conv 2")
    database.set_active_document(conv2, "doc-int-1")

    conv3 = database.create_conversation("Conv 3")
    database.set_active_document(conv3, "doc-int-2")

    mock_retriever = MagicMock()
    mock_retriever.retrieve.return_value = [{"page": 1, "text": "Alpha content"}]

    monkeypatch.setattr("app.routes.ask_pdf.load_document", lambda doc_id: {"chunks": []})
    monkeypatch.setattr("app.routes.ask_pdf.build_retreiver", lambda doc_id, doc: mock_retriever)
    monkeypatch.setattr("app.routes.ask_pdf.extract_citations", lambda answer, chunks: [{"page": 1}])
    monkeypatch.setattr("app.routes.ask_pdf.structured_prompt", lambda h, c, q: f"{h}\n{q}")

    emb_map = {
        "What is Alpha?": _unit_vec([1.0, 0.0, 0.0]),
        "Tell me about Alpha": _unit_vec([0.99, 0.1, 0.0]),
        "Follow up question": _unit_vec([0.99, 0.1, 0.0]),
    }
    monkeypatch.setattr("app.routes.ask_pdf.create_embedding", lambda q: emb_map[q])

    llm_calls = []

    def fake_ask_llm(prompt):
        llm_calls.append(prompt)
        return "Alpha is the first letter [p. 1]."

    monkeypatch.setattr("app.routes.ask_pdf.ask_llm", fake_ask_llm)

    # 1. First question -> misses cache, calls LLM
    res1 = client.post("/ask-pdf", json={"conversation_id": conv1, "question": "What is Alpha?"})
    assert res1.status_code == 200
    assert len(llm_calls) == 1

    # 2. Similar question on same doc in a new conversation (no history) -> hits cache, no LLM call
    res2 = client.post("/ask-pdf", json={"conversation_id": conv2, "question": "Tell me about Alpha"})
    assert res2.status_code == 200
    assert res2.json()["answer"] == res1.json()["answer"]
    assert res2.json()["sources"] == res1.json()["sources"]
    assert len(llm_calls) == 1

    # 3. Follow-up question in conv1 (has history) -> bypasses cache, calls LLM
    res3 = client.post("/ask-pdf", json={"conversation_id": conv1, "question": "Follow up question"})
    assert res3.status_code == 200
    assert len(llm_calls) == 2

    # 4. Same question on a different document -> misses cache, calls LLM
    res4 = client.post("/ask-pdf", json={"conversation_id": conv3, "question": "What is Alpha?"})
    assert res4.status_code == 200
    assert len(llm_calls) == 3

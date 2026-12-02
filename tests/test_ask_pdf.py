import httpx
import groq
import pytest

from app.rag.cache import STORAGE_DIR


def ask(client, conversation_id, question="What is the capital of France?"):
    return client.post("/ask-pdf", json={"conversation_id": conversation_id, "question": question})


# ---- validation: the checks that run before the LLM is called -----------------

def test_no_document_attached_is_400(client, fake_llm):
    conversation_id = client.post("/conversations").json()["conversation_id"]

    response = ask(client, conversation_id)

    assert response.status_code == 400
    assert "Upload a PDF first" in response.json()["detail"]
    assert fake_llm.calls == []


def test_unknown_conversation_is_400(client, fake_llm):
    assert ask(client, "does-not-exist").status_code == 400


def test_document_missing_from_database_is_404(client, db, fake_llm):
    conversation_id = client.post("/conversations").json()["conversation_id"]
    db.set_active_document(conversation_id, "ghost-document")

    response = ask(client, conversation_id)

    assert response.status_code == 404
    assert response.json()["detail"] == "Document not found."
    assert fake_llm.calls == []


def test_document_files_missing_is_404(client, db, fake_llm):
    conversation_id = client.post("/conversations").json()["conversation_id"]
    db.store_document("doc-1", "lost.pdf", 1, "text")
    db.set_active_document(conversation_id, "doc-1")

    response = ask(client, conversation_id)

    assert response.status_code == 404
    assert "upload the PDF again" in response.json()["detail"]
    assert not (STORAGE_DIR / "doc-1").exists(), "a failed read must not create folders"


# ---- the happy path, using a real PDF, real parser, chunker, FAISS ------------

def test_ask_returns_answer_and_document_info(client, conversation_with_pdf, fake_llm):
    conversation_id, _ = conversation_with_pdf

    response = ask(client, conversation_id)

    assert response.status_code == 200
    body = response.json()
    assert body["answer"] == "Fake answer."
    assert body["filename"] == "france.pdf"
    assert body["pages"] == 1


def test_prompt_contains_document_text_and_question(client, conversation_with_pdf, fake_llm):
    conversation_id, _ = conversation_with_pdf

    ask(client, conversation_id, "What is the capital of France?")

    prompt = fake_llm.calls[0]
    assert "Paris" in prompt
    assert "What is the capital of France?" in prompt


def test_question_and_answer_are_saved_to_history(client, conversation_with_pdf, fake_llm):
    conversation_id, _ = conversation_with_pdf

    ask(client, conversation_id, "First question")

    messages = client.get(f"/conversations/{conversation_id}/messages").json()["messages"]
    assert len(messages) == 1
    assert messages[0]["question"] == "First question"
    assert messages[0]["answer"] == "Fake answer."


def test_second_question_sees_earlier_history(client, conversation_with_pdf, fake_llm):
    conversation_id, _ = conversation_with_pdf

    ask(client, conversation_id, "First question")
    ask(client, conversation_id, "Second question")

    assert "First question" in fake_llm.calls[1]
    assert "Fake answer." in fake_llm.calls[1]


def test_index_is_cached_after_first_question(client, conversation_with_pdf, fake_llm):
    conversation_id, document_id = conversation_with_pdf
    folder = STORAGE_DIR / document_id
    assert not (folder / "faiss.index").exists()

    ask(client, conversation_id)

    assert (folder / "faiss.index").exists()
    assert (folder / "chunks.pkl").exists()


# ---- Groq failures: clear message, and nothing saved to history ---------------

_request = httpx.Request("POST", "https://api.groq.com")


def _status_error(cls, code):
    return cls("boom", response=httpx.Response(code, request=_request), body=None)


@pytest.mark.parametrize(
    "error, status, expected",
    [
        (_status_error(groq.RateLimitError, 429), 429, "rate limited"),
        (_status_error(groq.AuthenticationError, 401), 502, "GROQ_API_KEY"),
        (groq.APIConnectionError(request=_request), 503, "Could not reach"),
        (groq.APITimeoutError(request=_request), 503, "Could not reach"),
        (_status_error(groq.InternalServerError, 500), 502, "request failed"),
        (groq.GroqError("api_key must be set"), 502, "request failed"),
    ],
    ids=["rate-limit", "bad-key", "connection", "timeout", "groq-500", "missing-key"],
)
def test_groq_failures_return_clear_errors(client, conversation_with_pdf, monkeypatch, db, error, status, expected):
    conversation_id, _ = conversation_with_pdf

    def broken(prompt):
        raise error

    monkeypatch.setattr("app.routes.ask_pdf.ask_llm", broken)

    response = ask(client, conversation_id)

    assert response.status_code == status
    assert expected in response.json()["detail"]
    assert db.get_conversation_messages(conversation_id) == []


# ---- citations ----------------------------------------------------------------

def test_prompt_shows_numbered_passages_with_pages(client, conversation_with_pdf, fake_llm):
    conversation_id, _ = conversation_with_pdf

    ask(client, conversation_id)

    prompt = fake_llm.calls[0]
    assert "[1] (page 1)" in prompt
    assert "['" not in prompt, "passages must not be printed as a Python list"


def test_answer_without_citations_has_no_sources(client, conversation_with_pdf, fake_llm):
    conversation_id, _ = conversation_with_pdf

    assert ask(client, conversation_id).json()["sources"] == []


def test_cited_passages_are_returned_with_pages(client, conversation_with_pdf, fake_llm):
    conversation_id, _ = conversation_with_pdf
    fake_llm.reply = "The capital of France is Paris [1]."

    sources = ask(client, conversation_id).json()["sources"]

    assert [s["id"] for s in sources] == [1]
    assert sources[0]["pages"] == [1]
    assert "Paris" in sources[0]["text"]


def test_invented_citation_numbers_are_dropped(client, conversation_with_pdf, fake_llm):
    conversation_id, _ = conversation_with_pdf
    fake_llm.reply = "Something [99]."

    assert ask(client, conversation_id).json()["sources"] == []


def test_sources_survive_reloading_the_conversation(client, conversation_with_pdf, fake_llm):
    conversation_id, _ = conversation_with_pdf
    fake_llm.reply = "Paris [1]."
    ask(client, conversation_id)

    messages = client.get(f"/conversations/{conversation_id}/messages").json()["messages"]
    chat = client.get(f"/conversations/{conversation_id}").json()["chat"]

    assert messages[0]["sources"][0]["pages"] == [1]
    assert chat[0]["sources"] == messages[0]["sources"]


def test_old_citation_numbers_are_not_shown_to_the_model_again(client, conversation_with_pdf, fake_llm):
    conversation_id, _ = conversation_with_pdf
    fake_llm.reply = "Paris [1]."
    ask(client, conversation_id, "First question")
    ask(client, conversation_id, "Second question")

    history_part = fake_llm.calls[1].split("Chat History/Context:")[1].split("Passages:")[0]
    assert "Paris" in history_part and "[1]" not in history_part

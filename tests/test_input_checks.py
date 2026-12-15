import httpx
import pytest
from groq import APIConnectionError, BadRequestError


def test_upload_to_missing_conversation_is_404(client, pdf_bytes):
    response = client.post(
        "/upload?conversation_id=missing",
        files={"file": ("a.pdf", pdf_bytes, "application/pdf")},
    )
    assert response.status_code == 404


def test_attach_missing_document_is_404(client):
    conversation_id = client.post("/conversations").json()["conversation_id"]
    response = client.patch(f"/conversations/{conversation_id}/document?document_id=missing")
    assert response.status_code == 404


def test_attach_to_missing_conversation_is_404(client, conversation_with_pdf):
    _, document_id = conversation_with_pdf
    response = client.patch(f"/conversations/missing/document?document_id={document_id}")
    assert response.status_code == 404


def test_rename_missing_conversation_is_404(client):
    assert client.patch("/conversations/missing/title?title=x").status_code == 404


@pytest.mark.parametrize("question", ["", "   "])
def test_empty_question_never_reaches_the_model(client, conversation_with_pdf, fake_llm, question):
    conversation_id, _ = conversation_with_pdf
    response = client.post("/ask-pdf", json={"conversation_id": conversation_id, "question": question})
    assert response.status_code == 400
    assert fake_llm.calls == []


_request = httpx.Request("POST", "https://api.groq.com")


@pytest.mark.parametrize(
    "error, status",
    [
        (APIConnectionError(request=_request), 503),
        (BadRequestError("bad audio", response=httpx.Response(400, request=_request), body=None), 400),
    ],
)
def test_transcription_errors_are_reported(client, monkeypatch, error, status):
    def fail(path):
        raise error

    monkeypatch.setattr("app.routes.transcribe.transcribe_audio", fail)
    response = client.post("/transcribe", files={"file": ("a.webm", b"x", "audio/webm")})
    assert response.status_code == status

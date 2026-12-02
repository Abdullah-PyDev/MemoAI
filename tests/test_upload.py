from pathlib import Path


def test_rejects_non_pdf(client):
    conversation_id = client.post("/conversations").json()["conversation_id"]

    response = client.post(
        f"/upload?conversation_id={conversation_id}",
        files={"file": ("notes.txt", b"hello", "text/plain")},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Uploaded file must be a PDF"


def test_upload_stores_document_and_links_it(client, db, pdf_bytes):
    conversation_id = client.post("/conversations").json()["conversation_id"]

    response = client.post(
        f"/upload?conversation_id={conversation_id}",
        files={"file": ("france.pdf", pdf_bytes, "application/pdf")},
    )

    assert response.status_code == 200
    document_id = response.json()["document_id"]

    row = db.get_document(document_id)
    assert row["filename"] == "france.pdf"
    assert row["pages"] == 1
    assert "Paris" in row["text"]
    assert db.get_active_document_id(conversation_id) == document_id
    assert (Path("storage") / document_id / "document.pkl").exists()


def test_corrupt_pdf_is_rejected_with_a_client_error(client):
    conversation_id = client.post("/conversations").json()["conversation_id"]

    response = client.post(
        f"/upload?conversation_id={conversation_id}",
        files={"file": ("broken.pdf", b"this is not a pdf", "application/pdf")},
    )

    assert 400 <= response.status_code < 500


def test_pdf_without_text_is_rejected_with_a_clear_message(client):
    import pymupdf

    doc = pymupdf.open()
    doc.new_page()          # a blank page, like a scan with no text layer
    blank = doc.tobytes()
    conversation_id = client.post("/conversations").json()["conversation_id"]

    response = client.post(
        f"/upload?conversation_id={conversation_id}",
        files={"file": ("scan.pdf", blank, "application/pdf")},
    )

    assert response.status_code == 400
    assert "OCR" in response.json()["detail"]

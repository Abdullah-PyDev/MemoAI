def test_create_and_list(client):
    created = client.post("/conversations")
    assert created.status_code == 200
    conversation_id = created.json()["conversation_id"]

    listed = client.get("/conversations").json()["conversations"]
    assert [c["id"] for c in listed] == [conversation_id]
    assert listed[0]["title"] == "New Conversation"


def test_get_conversation_without_document(client):
    conversation_id = client.post("/conversations").json()["conversation_id"]

    body = client.get(f"/conversations/{conversation_id}").json()

    assert body["conversation"]["id"] == conversation_id
    assert body["chat"] == []
    assert body["document"] is None


def test_get_unknown_conversation_is_404(client):
    response = client.get("/conversations/does-not-exist")
    assert response.status_code == 404
    assert response.json()["detail"] == "Conversation not found"


def test_messages_empty_for_new_conversation(client):
    conversation_id = client.post("/conversations").json()["conversation_id"]
    assert client.get(f"/conversations/{conversation_id}/messages").json() == {"messages": []}


def test_rename_conversation(client):
    conversation_id = client.post("/conversations").json()["conversation_id"]

    response = client.patch(f"/conversations/{conversation_id}/title", params={"title": "Tax notes"})

    assert response.status_code == 200
    assert client.get(f"/conversations/{conversation_id}").json()["conversation"]["title"] == "Tax notes"


def test_change_document(client, db):
    conversation_id = client.post("/conversations").json()["conversation_id"]
    db.store_document("doc-1", "a.pdf", 2, "text")

    response = client.patch(f"/conversations/{conversation_id}/document", params={"document_id": "doc-1"})

    assert response.status_code == 200
    body = client.get(f"/conversations/{conversation_id}").json()
    assert body["document"]["filename"] == "a.pdf"


def test_delete_conversation(client):
    conversation_id = client.post("/conversations").json()["conversation_id"]

    assert client.delete(f"/conversations/{conversation_id}").status_code == 200
    assert client.get(f"/conversations/{conversation_id}").status_code == 404


def test_delete_unknown_conversation_is_404(client):
    assert client.delete("/conversations/does-not-exist").status_code == 404


def test_delete_removes_its_messages(client, conversation_with_pdf, fake_llm, db):
    conversation_id, _ = conversation_with_pdf
    client.post("/ask-pdf", json={"conversation_id": conversation_id, "question": "Capital of France?"})
    assert db.get_conversation_messages(conversation_id)

    client.delete(f"/conversations/{conversation_id}")

    assert db.get_conversation_messages(conversation_id) == []

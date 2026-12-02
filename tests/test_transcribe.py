import os


def test_transcribe_returns_text_and_removes_temp_file(client, monkeypatch):
    seen = {}

    def fake_transcribe(path):
        seen["path"] = path
        assert os.path.exists(path)
        return "hello world"

    monkeypatch.setattr("app.routes.transcribe.transcribe_audio", fake_transcribe)

    response = client.post("/transcribe", files={"file": ("recording.webm", b"audio-bytes", "audio/webm")})

    assert response.status_code == 200
    assert response.json() == {"text": "hello world"}
    assert not os.path.exists(seen["path"]), "temp audio file should be deleted"

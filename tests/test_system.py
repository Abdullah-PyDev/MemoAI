def test_home(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "message" in response.json()


def test_help(client):
    assert client.get("/help").status_code == 200


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}

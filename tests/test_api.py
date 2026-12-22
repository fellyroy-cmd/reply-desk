"""Tests for the FastAPI endpoints, run against the real demo owner-info
file (no mocking the matcher) -- these prove the wiring between the HTTP
layer and the matcher actually works, not just that the matcher alone is
correct."""


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_index_serves_html(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "Reply" in response.text


def test_enquiry_matched_case(client):
    response = client.post("/enquiry", json={"enquiry": "What are your hours?"})
    assert response.status_code == 200
    body = response.json()
    assert body["matched"] is True
    assert body["mode"] == "demo"
    assert body["shop_name"] == "Lagos Bloom Bakery (DEMO)"
    assert body["matched_field"] == "hours"


def test_enquiry_no_match_case(client):
    response = client.post("/enquiry", json={"enquiry": "Do you sell wedding dresses?"})
    assert response.status_code == 200
    body = response.json()
    assert body["matched"] is False
    assert body["matched_field"] is None
    assert "lagos bloom bakery" in body["reply"].lower()


def test_enquiry_rejects_empty_string():
    """Pydantic's min_length=1 should reject this before it ever reaches
    the matcher -- a 422, not a 200 with a weird reply."""
    from fastapi.testclient import TestClient
    from replydesk.main import app

    client = TestClient(app)
    response = client.post("/enquiry", json={"enquiry": ""})
    assert response.status_code == 422


def test_enquiry_rejects_missing_field(client):
    response = client.post("/enquiry", json={})
    assert response.status_code == 422

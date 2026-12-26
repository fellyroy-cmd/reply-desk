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


def test_index_serves_the_paste_edit_approve_copy_page(client):
    """Week 3's milestone: the real page, not the Week 1/2 placeholder --
    checks the actual elements a person needs are present (an enquiry box,
    a way to trigger a draft, an editable draft box, approve and copy
    actions), not just that some HTML came back."""
    response = client.get("/")
    body = response.text

    assert 'id="enquiry-input"' in body
    assert 'id="draft-btn"' in body
    assert 'id="draft-output"' in body
    assert 'id="approve-btn"' in body
    assert 'id="copy-btn"' in body
    # The page must call the real /enquiry endpoint, not a stub.
    assert "/enquiry" in body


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


def test_enquiry_reports_claude_mode_when_key_configured(client, monkeypatch):
    """CI has no ANTHROPIC_API_KEY, so this test supplies one plus a mocked
    SDK client -- it proves the HTTP layer reports mode: "claude" (not a
    hardcoded "demo") once a key is set, without making a real API call."""
    import json

    monkeypatch.setenv("ANTHROPIC_API_KEY", "fake-key-for-test")

    class FakeTextBlock:
        type = "text"
        text = json.dumps({"matched": True, "reply": "Claude's answer via the API."})

    class FakeMessage:
        content = [FakeTextBlock()]

    class FakeAnthropicClient:
        def __init__(self, api_key):
            self.messages = self

        def create(self, **kwargs):
            return FakeMessage()

    monkeypatch.setattr("replydesk.claude_matcher.anthropic.Anthropic", FakeAnthropicClient)

    response = client.post("/enquiry", json={"enquiry": "What are your hours?"})

    assert response.status_code == 200
    body = response.json()
    assert body["mode"] == "claude"
    assert body["matched"] is True
    assert body["reply"] == "Claude's answer via the API."

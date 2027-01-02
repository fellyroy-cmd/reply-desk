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


def test_index_serves_the_enquiry_list_section(client):
    """Week 4's second increment: the page now has somewhere to show the
    approved enquiries, not just a form that drafts and approves one at a
    time -- checks the list container, the refresh control, and that the
    page actually calls the real /enquiries endpoint (not a stub)."""
    response = client.get("/")
    body = response.text

    assert 'id="enquiry-list"' in body
    assert 'id="refresh-list-btn"' in body
    assert "/enquiries" in body


def test_index_serves_the_followup_toggle(client):
    """Follow-up reminders' first visible piece: a toggle that re-fetches
    the list filtered to unmatched-only, plus a count badge -- checks the
    toggle button, the count element, and that the page actually calls the
    real `?unmatched_only=true` query param (not a stub)."""
    response = client.get("/")
    body = response.text

    assert 'id="followup-toggle-btn"' in body
    assert 'id="followup-count"' in body
    assert "unmatched_only=true" in body


def test_index_has_the_needs_followup_card_label(client):
    """Week 4's closing piece: every enquiry card for an unmatched (still
    needs a human answer) row gets a visible pink label, not just a subtler
    grey left border -- checks the label's CSS class, its text, and that
    `renderEnquiryCard` only appends it when `row.matched` is false."""
    response = client.get("/")
    body = response.text

    assert "followup-label" in body
    assert "NEEDS FOLLOW-UP" in body
    assert "!row.matched" in body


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


def test_approve_persists_the_owners_edited_reply(client, isolated_db):
    """Week 4's first increment: Approve must store the FINAL reply text --
    which may differ from whatever the matcher originally drafted, since
    the page lets the owner edit the draft box before approving -- not
    re-run the matcher on it."""
    response = client.post(
        "/enquiry/approve",
        json={
            "enquiry": "What are your hours?",
            "reply": "We're open Mon-Sat 9-6 (edited by the owner).",
            "matched": True,
            "matched_field": "hours",
            "mode": "demo",
            "shop_name": "Lagos Bloom Bakery (DEMO)",
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "approved"
    assert body["enquiry"]["reply"] == "We're open Mon-Sat 9-6 (edited by the owner)."
    assert body["enquiry"]["id"] is not None
    assert "approved_at" in body["enquiry"]


def test_approve_rejects_missing_reply(client, isolated_db):
    response = client.post(
        "/enquiry/approve",
        json={
            "enquiry": "What are your hours?",
            "matched": True,
            "mode": "demo",
            "shop_name": "Shop",
        },
    )
    assert response.status_code == 422


def test_enquiries_list_is_empty_before_any_approval(client, isolated_db):
    response = client.get("/enquiries")
    assert response.status_code == 200
    assert response.json() == {"enquiries": []}


def test_enquiries_list_shows_approved_enquiries_most_recent_first(client, isolated_db):
    client.post(
        "/enquiry/approve",
        json={
            "enquiry": "First enquiry",
            "reply": "First reply",
            "matched": True,
            "matched_field": "hours",
            "mode": "demo",
            "shop_name": "Shop",
        },
    )
    client.post(
        "/enquiry/approve",
        json={
            "enquiry": "Second enquiry",
            "reply": "Second reply",
            "matched": False,
            "matched_field": None,
            "mode": "demo",
            "shop_name": "Shop",
        },
    )

    response = client.get("/enquiries")
    assert response.status_code == 200
    body = response.json()
    assert len(body["enquiries"]) == 2
    assert body["enquiries"][0]["enquiry"] == "Second enquiry"
    assert body["enquiries"][1]["enquiry"] == "First enquiry"


def test_enquiries_list_unmatched_only_filter(client, isolated_db):
    """Follow-up reminders: `/enquiries?unmatched_only=true` must return
    only the enquiries that were approved while flagged as "I don't know,
    ask the owner" -- these are exactly the ones a human still needs to
    answer for real."""
    client.post(
        "/enquiry/approve",
        json={
            "enquiry": "What are your hours?",
            "reply": "We're open Mon-Sat, 9am-6pm.",
            "matched": True,
            "matched_field": "hours",
            "mode": "demo",
            "shop_name": "Shop",
        },
    )
    client.post(
        "/enquiry/approve",
        json={
            "enquiry": "Do you sell wedding dresses?",
            "reply": "I couldn't find this in Shop's info. Flagging this one for the owner.",
            "matched": False,
            "matched_field": None,
            "mode": "demo",
            "shop_name": "Shop",
        },
    )

    response = client.get("/enquiries?unmatched_only=true")
    assert response.status_code == 200
    body = response.json()
    assert len(body["enquiries"]) == 1
    assert body["enquiries"][0]["enquiry"] == "Do you sell wedding dresses?"
    assert body["enquiries"][0]["matched"] is False


def test_full_flow_draft_then_approve_then_appears_in_list(client, isolated_db):
    """The realistic path: draft a reply via /enquiry, approve the (in this
    case unedited) draft via /enquiry/approve, then see it in /enquiries --
    proves the three endpoints actually fit together, not just each one in
    isolation."""
    draft_response = client.post("/enquiry", json={"enquiry": "What are your hours?"})
    draft = draft_response.json()

    approve_response = client.post(
        "/enquiry/approve",
        json={
            "enquiry": draft["enquiry"],
            "reply": draft["reply"],
            "matched": draft["matched"],
            "matched_field": draft["matched_field"],
            "mode": draft["mode"],
            "shop_name": draft["shop_name"],
        },
    )
    assert approve_response.status_code == 200

    list_response = client.get("/enquiries")
    enquiries = list_response.json()["enquiries"]
    assert len(enquiries) == 1
    assert enquiries[0]["enquiry"] == "What are your hours?"
    assert enquiries[0]["reply"] == draft["reply"]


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

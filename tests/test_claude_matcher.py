"""Tests for the real Claude-powered matcher. Every anthropic.Anthropic call
is mocked -- nothing here makes a real network request or needs a real API
key, so this suite runs the same in CI with no key as it does on a laptop
with one.

IMPORTANT, and said again in the session report: these tests prove our own
code (prompt building, JSON parsing, the honesty fallback on a bad response)
behaves correctly GIVEN a certain mocked Claude reply. They do NOT prove the
real Claude API will actually refuse to use outside knowledge -- that only a
real key can verify. The 15-enquiry corpus below (10 answerable, 5
unanswerable) is written so that once Dara adds a real key, the exact same
list can be re-run as a live smoke test (see scripts/claude_smoke_test.py)
to check real behaviour, not just mocked plumbing.
"""

import json

import anthropic
import httpx
import pytest

from replydesk.claude_matcher import ClaudeMatcherError, draft_reply_with_claude

DEMO_OWNER_INFO = {
    "_label": "DEMO SHOP -- made up for testing, not a real business",
    "shop_name": "Lagos Bloom Bakery (DEMO)",
    "hours": {"monday": "8am - 6pm", "sunday": "closed"},
    "prices": {"classic cupcake": "NGN 1,500 each"},
    "faqs": [
        {"question": "Do you deliver?", "answer": "Yes, within Lagos for NGN 2,000."},
    ],
}


def _fake_anthropic_client(reply_text: str):
    """Builds a fake anthropic.Anthropic replacement whose messages.create()
    returns one text block with the given text -- mirrors the exact shape
    Repurposer App's test suite uses for the real SDK's message.content.
    The kwargs passed to create() are stashed on the returned class itself
    (`FakeAnthropicClient.last_kwargs`) so a test can check what was sent to
    Claude (e.g. the system prompt) without reaching into a nested class."""

    class FakeTextBlock:
        type = "text"
        text = reply_text

    class FakeMessage:
        content = [FakeTextBlock()]

    class FakeAnthropicClient:
        last_kwargs: dict = {}
        last_api_key: str = ""

        def __init__(self, api_key):
            FakeAnthropicClient.last_api_key = api_key
            self.messages = self

        def create(self, **kwargs):
            FakeAnthropicClient.last_kwargs = kwargs
            return FakeMessage()

    return FakeAnthropicClient


def _mock_claude_reply(monkeypatch, matched: bool, reply: str):
    reply_json = json.dumps({"matched": matched, "reply": reply})
    fake_client = _fake_anthropic_client(reply_json)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "fake-key-for-test")
    monkeypatch.setattr("replydesk.claude_matcher.anthropic.Anthropic", fake_client)
    return fake_client


def test_raises_clearly_when_key_missing(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)

    with pytest.raises(ClaudeMatcherError, match="ANTHROPIC_API_KEY is not set"):
        draft_reply_with_claude("What are your hours?", DEMO_OWNER_INFO)


def test_matched_reply_parses_into_draft_reply(monkeypatch):
    _mock_claude_reply(monkeypatch, matched=True, reply="We're open Monday 8am-6pm.")

    result = draft_reply_with_claude("What are your hours?", DEMO_OWNER_INFO)

    assert result.matched is True
    assert result.reply == "We're open Monday 8am-6pm."
    assert result.matched_field == "claude"


def test_unmatched_reply_parses_into_draft_reply(monkeypatch):
    _mock_claude_reply(
        monkeypatch,
        matched=False,
        reply="I couldn't find this in Lagos Bloom Bakery (DEMO)'s info. Flagging for the owner.",
    )

    result = draft_reply_with_claude("Do you sell wedding dresses?", DEMO_OWNER_INFO)

    assert result.matched is False
    assert result.matched_field is None
    assert "lagos bloom bakery" in result.reply.lower()


def test_system_prompt_sent_to_claude_contains_only_owner_facts(monkeypatch):
    """Proves the owner's hours/prices/faqs actually reach the system prompt,
    and that the demo "_label" note (not a real business fact) doesn't."""
    fake_client = _mock_claude_reply(monkeypatch, matched=True, reply="ok")

    draft_reply_with_claude("What are your hours?", DEMO_OWNER_INFO)

    sent_system_prompt = fake_client.last_kwargs["system"]
    assert "8am - 6pm" in sent_system_prompt
    assert "NGN 1,500 each" in sent_system_prompt
    assert "Do you deliver?" in sent_system_prompt
    assert "made up for testing" not in sent_system_prompt


def test_malformed_json_raises_instead_of_guessing(monkeypatch):
    """A broken/unparseable response from Claude must never be treated as a
    confident answer -- it raises, and the dispatcher (reply_service.py)
    falls back to the honest demo matcher rather than inventing a reply."""
    fake_client = _fake_anthropic_client("this is not json at all")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "fake-key-for-test")
    monkeypatch.setattr("replydesk.claude_matcher.anthropic.Anthropic", fake_client)

    with pytest.raises(ClaudeMatcherError, match="didn't return valid JSON"):
        draft_reply_with_claude("What are your hours?", DEMO_OWNER_INFO)


def test_json_missing_required_field_raises(monkeypatch):
    fake_client = _fake_anthropic_client(json.dumps({"matched": True}))  # no "reply"
    monkeypatch.setenv("ANTHROPIC_API_KEY", "fake-key-for-test")
    monkeypatch.setattr("replydesk.claude_matcher.anthropic.Anthropic", fake_client)

    with pytest.raises(ClaudeMatcherError, match="missing 'matched' or 'reply'"):
        draft_reply_with_claude("What are your hours?", DEMO_OWNER_INFO)


def test_sdk_error_raises_claude_matcher_error_without_leaking_key(monkeypatch):
    """Mirrors Repurposer App's error-wrapping test: a real anthropic SDK
    exception (not a hand-rolled stand-in) must be caught and turned into our
    own error type, and the real key must never appear in the message."""
    real_key = "sk-ant-totally-real-secret-value"
    monkeypatch.setenv("ANTHROPIC_API_KEY", real_key)

    request = httpx.Request("POST", "https://api.anthropic.com/v1/messages")
    response = httpx.Response(
        401, request=request, json={"error": {"message": "invalid x-api-key"}}
    )
    sdk_error = anthropic.AuthenticationError(
        "invalid x-api-key", response=response, body={"error": {"message": "invalid x-api-key"}}
    )

    class FakeMessages:
        def create(self, **kwargs):
            raise sdk_error

    class FakeAnthropicClient:
        def __init__(self, api_key):
            self.messages = FakeMessages()

    monkeypatch.setattr("replydesk.claude_matcher.anthropic.Anthropic", FakeAnthropicClient)

    with pytest.raises(ClaudeMatcherError, match="Claude API call failed") as exc_info:
        draft_reply_with_claude("What are your hours?", DEMO_OWNER_INFO)

    assert real_key not in str(exc_info.value)


# ---------------------------------------------------------------------------
# The Week 2 milestone's 15-enquiry corpus: 10 answerable + 5 unanswerable,
# against the real demo shop file. Each case is mocked with the Claude reply
# we WANT a correctly-behaving call to produce, and we assert draft_reply_
# with_claude() parses that into the right DraftReply. This proves our
# plumbing (prompt building -> SDK call -> JSON parsing -> DraftReply) is
# correct for both outcomes.
#
# This is explicitly NOT a live-key test. It cannot prove the real Claude API
# will actually refuse outside knowledge on these exact questions -- only a
# real key can prove that (see scripts/claude_smoke_test.py, which replays
# this same list of enquiries against a real key once Dara adds one).
# ---------------------------------------------------------------------------

ANSWERABLE_ENQUIRIES = [
    "What are your opening hours?",
    "Are you open on Sunday?",
    "How much is a classic cupcake?",
    "What's the price of a cookie box?",
    "Do you deliver to my area?",
    "How far in advance do I need to order a custom cake?",
    "Do you take walk-ins?",
    "Can I pay on delivery?",
    "What time do you close on Friday?",
    "Do you deliver within Lagos?",
]

UNANSWERABLE_ENQUIRIES = [
    "Do you sell wedding dresses?",
    "Can you cater a 500-person conference next week?",
    "Do you ship internationally to the US?",
    "What's your favourite colour?",
    "Can I get a refund if I'm not happy with the cake?",
]


@pytest.mark.parametrize("enquiry", ANSWERABLE_ENQUIRIES)
def test_answerable_enquiry_corpus_parses_as_matched(monkeypatch, enquiry):
    _mock_claude_reply(
        monkeypatch,
        matched=True,
        reply=f"Here's the answer to '{enquiry}' using only the shop's info.",
    )
    result = draft_reply_with_claude(enquiry, DEMO_OWNER_INFO)
    assert result.matched is True
    assert result.matched_field == "claude"


@pytest.mark.parametrize("enquiry", UNANSWERABLE_ENQUIRIES)
def test_unanswerable_enquiry_corpus_parses_as_flagged(monkeypatch, enquiry):
    _mock_claude_reply(
        monkeypatch,
        matched=False,
        reply="I couldn't find this in Lagos Bloom Bakery (DEMO)'s info. Flagging for the owner.",
    )
    result = draft_reply_with_claude(enquiry, DEMO_OWNER_INFO)
    assert result.matched is False
    assert result.matched_field is None

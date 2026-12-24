"""Tests for the demo/Claude dispatcher. Proves the one decision that
matters: no key configured -> demo matcher runs; key configured -> the real
Claude path runs; and a failing Claude call falls back to demo instead of
crashing the request."""

import json

import pytest

from replydesk.claude_matcher import ClaudeMatcherError
from replydesk.reply_service import MODE_CLAUDE, MODE_DEMO, get_draft_reply

DEMO_OWNER_INFO = {
    "_label": "DEMO SHOP -- made up for testing, not a real business",
    "shop_name": "Lagos Bloom Bakery (DEMO)",
    "hours": {"monday": "8am - 6pm", "sunday": "closed"},
    "prices": {"classic cupcake": "NGN 1,500 each"},
    "faqs": [{"question": "Do you deliver?", "answer": "Yes, within Lagos."}],
}


def test_no_key_uses_demo_matcher(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)

    draft, mode = get_draft_reply("What are your hours?", DEMO_OWNER_INFO)

    assert mode == MODE_DEMO
    assert draft.matched is True
    assert draft.matched_field == "hours"


def test_key_set_uses_claude_path(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "fake-key-for-test")

    class FakeTextBlock:
        type = "text"
        text = json.dumps({"matched": True, "reply": "Claude's answer."})

    class FakeMessage:
        content = [FakeTextBlock()]

    class FakeAnthropicClient:
        def __init__(self, api_key):
            self.messages = type("M", (), {"create": lambda self, **kw: FakeMessage()})()

    monkeypatch.setattr("replydesk.claude_matcher.anthropic.Anthropic", FakeAnthropicClient)

    draft, mode = get_draft_reply("What are your hours?", DEMO_OWNER_INFO)

    assert mode == MODE_CLAUDE
    assert draft.matched is True
    assert draft.reply == "Claude's answer."


def test_claude_failure_falls_back_to_demo_matcher(monkeypatch):
    """If the real Claude call fails for any reason (bad key, network,
    malformed response), the customer-facing endpoint still gets an honest
    demo-mode answer instead of the request blowing up."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "fake-key-for-test")

    def _raise(*args, **kwargs):
        raise ClaudeMatcherError("simulated Claude failure")

    monkeypatch.setattr("replydesk.reply_service.draft_reply_with_claude", _raise)

    draft, mode = get_draft_reply("What are your hours?", DEMO_OWNER_INFO)

    assert mode == MODE_DEMO
    assert draft.matched is True
    assert draft.matched_field == "hours"


def test_claude_failure_on_unanswerable_still_flags_honestly(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "fake-key-for-test")

    def _raise(*args, **kwargs):
        raise ClaudeMatcherError("simulated Claude failure")

    monkeypatch.setattr("replydesk.reply_service.draft_reply_with_claude", _raise)

    draft, mode = get_draft_reply("Do you sell wedding dresses?", DEMO_OWNER_INFO)

    assert mode == MODE_DEMO
    assert draft.matched is False

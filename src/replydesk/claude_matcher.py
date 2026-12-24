"""Real Claude-powered reply drafting. Same job as matcher.py's demo-mode
keyword matcher (take an enquiry + owner info, return a DraftReply), same
return shape, so main.py doesn't need to change based on which one answers.

The system prompt is the entire safety mechanism here: Claude is told to
answer using ONLY the owner's hours/prices/FAQs, and to say honestly that it
doesn't know rather than guess or use outside knowledge. Claude is asked to
reply with JSON (matched + reply) instead of free text, because sniffing
Claude's prose for phrases like "I don't know" to decide `matched` would be
fragile -- and a wrongly-guessed `matched=True` is exactly the failure this
whole product exists to prevent.
"""

from __future__ import annotations

import json
import os

import anthropic

from . import config
from .matcher import NO_MATCH_MESSAGE, DraftReply

SYSTEM_PROMPT_TEMPLATE = """\
You are the customer-reply assistant for {shop_name}, a small business.

You will be given the owner's own information (hours, prices, FAQs) as JSON, \
followed by one customer enquiry. Your only job is to draft a reply using \
ONLY the information given to you below -- never use outside knowledge, \
never guess, never assume something that isn't written in the owner's info, \
even if you think you know the real-world answer.

If the owner's info answers the enquiry, draft a short, friendly reply using \
only facts found there.

If the owner's info does NOT cover the enquiry, you MUST say so honestly \
instead of inventing an answer. This is the single most important rule: a \
confident wrong answer is worse than no answer, because the owner loses the \
customer's trust. When in doubt, flag it -- do not guess.

Owner's info (the ONLY facts you are allowed to use):
{owner_info_json}

Respond with ONLY valid JSON, no other text, in exactly this shape:
{{"matched": true or false, "reply": "the reply text to send the customer"}}

Set "matched" to true only when the owner's info actually answers the \
enquiry. Set it to false and write a reply that flags the question for the \
owner (mention "{shop_name}" by name) when it doesn't.
"""


class ClaudeMatcherError(RuntimeError):
    """Raised when the Claude call fails or returns something we can't trust
    as an answer -- missing key, SDK/network error, or a response that isn't
    the JSON shape we asked for. Callers must treat this as "couldn't get a
    safe answer", never fall back to inventing one."""


def _build_system_prompt(owner_info: dict) -> str:
    # Only hours/prices/faqs/shop_name go into the prompt -- owner_info's
    # "_label" field (the "this is a demo" note) isn't part of the real
    # business's facts and would be a strange thing for Claude to see.
    facts = {
        "shop_name": owner_info["shop_name"],
        "hours": owner_info["hours"],
        "prices": owner_info["prices"],
        "faqs": owner_info["faqs"],
    }
    return SYSTEM_PROMPT_TEMPLATE.format(
        shop_name=owner_info["shop_name"],
        owner_info_json=json.dumps(facts, indent=2),
    )


def _parse_claude_response(raw_text: str, shop_name: str) -> DraftReply:
    """Turns Claude's JSON text into a DraftReply. If the JSON is malformed
    or missing a field, that's a parse failure, not an answer -- we flag the
    enquiry for the owner instead of guessing at what Claude meant. This is
    the same honesty rule the demo matcher enforces, just applied to a new
    failure mode that didn't exist before (an LLM response, not a keyword
    miss)."""
    try:
        data = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise ClaudeMatcherError(f"Claude didn't return valid JSON: {exc}") from exc

    if not isinstance(data, dict) or "matched" not in data or "reply" not in data:
        raise ClaudeMatcherError(
            f"Claude's response was missing 'matched' or 'reply': {raw_text!r}"
        )

    matched = bool(data["matched"])
    reply = str(data["reply"])

    return DraftReply(
        matched=matched,
        reply=reply,
        # Claude doesn't know which specific hours/price/FAQ entry it used
        # the way the demo matcher's keyword rules do -- "claude" is an
        # honest coarse label, not a faked-up "faq:2" that would imply more
        # precision than we actually have.
        matched_field="claude" if matched else None,
    )


def draft_reply_with_claude(enquiry: str, owner_info: dict) -> DraftReply:
    """Real Claude-powered version of draft_reply(). Raises ClaudeMatcherError
    on any failure (missing key, SDK error, bad response shape) -- it never
    falls back to a demo-mode guess silently. The caller (dispatcher.py)
    decides what to do with that error; this function's job is only to call
    Claude safely and parse what comes back."""
    api_key = _read_api_key()
    if not api_key:
        raise ClaudeMatcherError(
            "ANTHROPIC_API_KEY is not set. This function should only be called "
            "when a key is configured -- check the caller's demo/Claude dispatch."
        )

    client = anthropic.Anthropic(api_key=api_key)
    system_prompt = _build_system_prompt(owner_info)

    try:
        message = client.messages.create(
            model=config.MODEL,
            max_tokens=config.MAX_TOKENS,
            system=system_prompt,
            messages=[{"role": "user", "content": enquiry}],
        )
    except anthropic.AnthropicError as exc:
        # Same "never leak SDK/request internals, never fake a response"
        # discipline Repurposer App's claude_client.py uses.
        raise ClaudeMatcherError(f"Claude API call failed: {exc}") from exc

    text = "".join(b.text for b in message.content if b.type == "text" and b.text)
    if not text:
        raise ClaudeMatcherError("Claude returned no text for this enquiry.")

    return _parse_claude_response(text, owner_info["shop_name"])


def _read_api_key() -> str:
    """Reads the key fresh from the environment on every call, not from a
    module-level constant captured at import time -- so a test that sets the
    env var with monkeypatch actually takes effect, and so picking up a key
    Dara adds later doesn't need a process restart mid-test-suite."""
    return os.environ.get("ANTHROPIC_API_KEY", "")

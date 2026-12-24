"""Picks which reply drafter to use: the real Claude call when a key is
configured, the demo-mode keyword matcher when it isn't. This is the one
place that decision gets made -- main.py just calls get_draft_reply() and
doesn't need to know or care which path actually ran.

Keeping the demo-mode fallback alive on purpose: the brief promises Reply
Desk "runs with zero setup", and that stays true even after the real Claude
call exists. A deploy with no key configured (or a Claude call that fails)
still drafts something useful instead of the app simply breaking.
"""

from __future__ import annotations

import os

from .claude_matcher import ClaudeMatcherError, draft_reply_with_claude
from .matcher import DraftReply, draft_reply

MODE_CLAUDE = "claude"
MODE_DEMO = "demo"


def get_draft_reply(enquiry: str, owner_info: dict) -> tuple[DraftReply, str]:
    """Returns (DraftReply, mode) where mode is "claude" or "demo" -- the
    caller reports this back to the customer/owner so it's always clear
    whether a real AI call answered or the demo matcher did.

    Read fresh from the environment on every call (not a cached constant),
    the same reason claude_matcher._read_api_key() does it: so a key Dara
    adds mid-session, or a monkeypatched key in a test, actually takes
    effect without restarting the process.
    """
    api_key = os.environ.get("ANTHROPIC_API_KEY", "")

    if not api_key:
        return draft_reply(enquiry, owner_info), MODE_DEMO

    try:
        return draft_reply_with_claude(enquiry, owner_info), MODE_CLAUDE
    except ClaudeMatcherError:
        # A failed Claude call (bad key, network, malformed response) falls
        # back to the demo matcher rather than surfacing a 500 to the
        # customer-facing endpoint. The demo matcher's own "I couldn't find
        # this" fallback is still an honest answer, just a less capable one
        # -- never a guess, and never a hard crash for the owner's page.
        return draft_reply(enquiry, owner_info), MODE_DEMO

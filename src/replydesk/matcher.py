"""Demo-mode reply drafting: simple keyword matching against the owner's
info, no LLM call. This is a stand-in for Week 2's real Claude call -- same
job (take an enquiry + owner info, return a drafted reply), same function
shape, so the endpoint in main.py won't need to change when the real call
drops in behind it.

The one rule that matters most: if the enquiry isn't covered by the owner's
info, say so and flag it for the owner. Never invent an answer. A fake
"confident" reply to a question Reply Desk can't actually answer is worse
than no reply at all -- it's the one thing the brief calls out by name.
"""

import re
from dataclasses import dataclass
from typing import Any

NO_MATCH_MESSAGE = (
    "I couldn't find this in {shop_name}'s info. Flagging this one for the "
    "owner to answer directly."
)


@dataclass
class DraftReply:
    """What draft_reply() returns. matched tells the caller (and the tests)
    whether this was a real hit or the no-match fallback -- the UI and the
    real Claude version will both need to tell those two cases apart, so the
    bare reply string alone was never going to be enough."""

    matched: bool
    reply: str
    matched_field: str | None  # e.g. "hours", "prices:classic cupcake", "faq:0" -- None when matched is False


def _normalize(text: str) -> str:
    """Lowercases and strips punctuation so "deliver?" in a question and
    "deliver" in an enquiry are recognised as the same word -- without this,
    every FAQ question ending in "?" would silently fail to match anything,
    since Python's `in` check is exact-substring, not word-aware."""
    text = text.lower().strip()
    return re.sub(r"[^\w\s]", "", text)


def _match_hours(enquiry: str, owner_info: dict[str, Any]) -> DraftReply | None:
    if "hour" not in enquiry and "open" not in enquiry and "close" not in enquiry:
        return None

    hours = owner_info["hours"]
    lines = [f"{day.capitalize()}: {time}" for day, time in hours.items()]
    reply = f"Our hours are:\n" + "\n".join(lines)
    return DraftReply(matched=True, reply=reply, matched_field="hours")


def _match_price(enquiry: str, owner_info: dict[str, Any]) -> DraftReply | None:
    if "price" not in enquiry and "cost" not in enquiry and "how much" not in enquiry:
        return None

    prices = owner_info["prices"]
    # Look for any priced item named in the enquiry first, so "how much is a
    # cookie box" answers specifically instead of dumping the whole list.
    # Matched on the item's core words (ignoring a parenthetical qualifier
    # like "(12 pieces)"), so "cookie box" still matches the item named
    # "cookie box (12 pieces)" without the customer having to quote it
    # exactly.
    for item, price in prices.items():
        core_name = re.sub(r"\([^)]*\)", "", item).strip()
        if core_name and _normalize(core_name) in enquiry:
            return DraftReply(
                matched=True,
                reply=f"{item.capitalize()}: {price}",
                matched_field=f"prices:{item}",
            )

    lines = [f"{item.capitalize()}: {price}" for item, price in prices.items()]
    reply = "Here's our price list:\n" + "\n".join(lines)
    return DraftReply(matched=True, reply=reply, matched_field="prices")


def _match_faq(enquiry: str, owner_info: dict[str, Any]) -> DraftReply | None:
    """Scores each FAQ by how many of its question's significant words
    (longer than 3 letters, so "do", "you", "the" don't count) show up in
    the enquiry, and returns the best scorer if it clears a minimum bar.
    Picking the best match instead of the first word-overlap hit stops a
    short, generic question from out-scoring a more specific one.

    Matched as whole words (enquiry.split(), not a substring check) -- a
    substring check would wrongly count "deliver" as present inside
    "delivery", matching the wrong FAQ just because one word happens to be a
    prefix of another."""
    enquiry_words = set(enquiry.split())

    best_score = 0
    best_index = -1
    for i, faq in enumerate(owner_info["faqs"]):
        question_words = {w for w in _normalize(faq["question"]).split() if len(w) > 3}
        score = len(question_words & enquiry_words)
        if score > best_score:
            best_score = score
            best_index = i

    if best_index == -1 or best_score < 1:
        return None

    faq = owner_info["faqs"][best_index]
    return DraftReply(matched=True, reply=faq["answer"], matched_field=f"faq:{best_index}")


# Checked in this order: hours and prices are unambiguous keyword hits, so
# they're checked before the fuzzier FAQ word-overlap scoring gets a say.
_MATCHERS = [_match_hours, _match_price, _match_faq]


def draft_reply(enquiry: str, owner_info: dict[str, Any]) -> DraftReply:
    """Demo-mode version of the reply drafter. Matches a customer enquiry
    against the owner's hours, prices and FAQs using plain keyword checks --
    no API call, no cost, runs with zero setup. Week 2 replaces this
    function's insides with a real Claude call; callers won't need to
    change."""
    normalized = _normalize(enquiry)

    for match_fn in _MATCHERS:
        result = match_fn(normalized, owner_info)
        if result is not None:
            return result

    return DraftReply(
        matched=False,
        reply=NO_MATCH_MESSAGE.format(shop_name=owner_info["shop_name"]),
        matched_field=None,
    )

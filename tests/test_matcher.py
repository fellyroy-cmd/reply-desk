"""Tests for the demo-mode matcher. The one that matters most: an enquiry
the owner's info doesn't cover must come back flagged, never a made-up
confident answer -- that's the core promise in the brief."""

from replydesk.matcher import draft_reply


def test_hours_question_matches(demo_owner_info):
    result = draft_reply("What are your opening hours?", demo_owner_info)
    assert result.matched is True
    assert result.matched_field == "hours"
    assert "monday" in result.reply.lower()


def test_specific_price_question_matches(demo_owner_info):
    result = draft_reply("How much is a cookie box?", demo_owner_info)
    assert result.matched is True
    assert result.matched_field == "prices:cookie box (12 pieces)"
    assert "6,000" in result.reply


def test_general_price_question_returns_full_list(demo_owner_info):
    result = draft_reply("What are your prices?", demo_owner_info)
    assert result.matched is True
    assert result.matched_field == "prices"
    assert "cupcake" in result.reply.lower()


def test_delivery_faq_matches(demo_owner_info):
    result = draft_reply("Do you deliver to my area?", demo_owner_info)
    assert result.matched is True
    assert result.matched_field == "faq:0"
    assert "2,000" in result.reply


def test_pay_on_delivery_faq_matches(demo_owner_info):
    result = draft_reply("Can I pay for it on delivery day?", demo_owner_info)
    assert result.matched is True
    assert result.matched_field == "faq:3"


def test_unanswerable_question_is_flagged_not_guessed(demo_owner_info):
    """The core honesty rule: an enquiry with no match in the owner's info
    must say so, not invent an answer. "Do you sell wedding dresses?" has
    zero overlap with anything in the DEMO shop's hours, prices or FAQs."""
    result = draft_reply("Do you sell wedding dresses?", demo_owner_info)
    assert result.matched is False
    assert result.matched_field is None
    assert "lagos bloom bakery" in result.reply.lower()


def test_empty_enquiry_is_flagged(demo_owner_info):
    result = draft_reply("", demo_owner_info)
    assert result.matched is False


def test_shop_name_appears_in_no_match_message(demo_owner_info):
    """Proves the no-match message actually mentions the real shop name --
    not a hardcoded placeholder that would look wrong on a different
    owner's file."""
    other_shop = dict(demo_owner_info)
    other_shop["shop_name"] = "Totally Different Shop Name"
    result = draft_reply("Do you sell wedding dresses?", other_shop)
    assert "Totally Different Shop Name" in result.reply

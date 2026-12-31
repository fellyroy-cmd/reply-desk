"""Tests for storage.py directly, below the HTTP layer -- proves the
database functions themselves write and read rows correctly, independent
of whether the API wiring on top of them is right (test_api.py covers
that separately)."""

from replydesk import storage


def test_save_and_list_round_trip(isolated_db):
    saved = storage.save_approved_enquiry(
        enquiry="What are your hours?",
        reply="We're open Mon-Sat, 9am-6pm.",
        matched=True,
        matched_field="hours",
        mode="demo",
        shop_name="Lagos Bloom Bakery (DEMO)",
        approved_at="2026-12-27T20:00:00+00:00",
    )

    assert saved.id is not None

    rows = storage.list_approved_enquiries()
    assert len(rows) == 1
    assert rows[0].id == saved.id
    assert rows[0].enquiry == "What are your hours?"
    assert rows[0].reply == "We're open Mon-Sat, 9am-6pm."
    assert rows[0].matched is True
    assert rows[0].matched_field == "hours"
    assert rows[0].mode == "demo"
    assert rows[0].shop_name == "Lagos Bloom Bakery (DEMO)"


def test_list_is_most_recent_first(isolated_db):
    storage.save_approved_enquiry(
        enquiry="First one",
        reply="Reply one",
        matched=True,
        matched_field="hours",
        mode="demo",
        shop_name="Shop",
        approved_at="2026-12-27T20:00:00+00:00",
    )
    storage.save_approved_enquiry(
        enquiry="Second one",
        reply="Reply two",
        matched=False,
        matched_field=None,
        mode="demo",
        shop_name="Shop",
        approved_at="2026-12-27T20:05:00+00:00",
    )

    rows = storage.list_approved_enquiries()
    assert [row.enquiry for row in rows] == ["Second one", "First one"]


def test_list_is_empty_when_nothing_approved_yet(isolated_db):
    assert storage.list_approved_enquiries() == []


def test_unmatched_only_filters_out_matched_rows(isolated_db):
    """Follow-up reminders' first building block: `unmatched_only=True`
    must return only the enquiries that got approved while flagged as
    "I don't know, ask the owner" -- the ones a human still needs to
    actually answer -- and leave out every matched one."""
    storage.save_approved_enquiry(
        enquiry="What are your hours?",
        reply="We're open Mon-Sat, 9am-6pm.",
        matched=True,
        matched_field="hours",
        mode="demo",
        shop_name="Shop",
        approved_at="2026-12-31T10:00:00+00:00",
    )
    storage.save_approved_enquiry(
        enquiry="Do you sell wedding dresses?",
        reply="I couldn't find this in Shop's info. Flagging this one for the owner.",
        matched=False,
        matched_field=None,
        mode="demo",
        shop_name="Shop",
        approved_at="2026-12-31T10:05:00+00:00",
    )

    rows = storage.list_approved_enquiries(unmatched_only=True)

    assert len(rows) == 1
    assert rows[0].enquiry == "Do you sell wedding dresses?"
    assert rows[0].matched is False


def test_unmatched_enquiry_can_be_approved_with_null_matched_field(isolated_db):
    """An unanswerable enquiry (matched=False) still has a reply -- the
    "I couldn't find this, flagging for the owner" message -- and the owner
    can still approve that flag being sent/recorded. matched_field stays
    NULL, same as the DraftReply shape upstream."""
    saved = storage.save_approved_enquiry(
        enquiry="Do you sell wedding dresses?",
        reply="I couldn't find this in Shop's info. Flagging this one for the owner to answer directly.",
        matched=False,
        matched_field=None,
        mode="demo",
        shop_name="Shop",
        approved_at="2026-12-27T20:10:00+00:00",
    )

    assert saved.matched is False
    assert saved.matched_field is None

    rows = storage.list_approved_enquiries()
    assert rows[0].matched is False
    assert rows[0].matched_field is None

# Reply Desk

Small businesses lose customers because enquiries wait — the owner is busy, asleep, or typing the
same answer again. Reply Desk drafts a reply to a customer enquiry using **only the business
owner's own information** (hours, prices, FAQs). If the answer isn't in there, it says so instead
of guessing — the owner approves every reply before it goes out.

**Status: Week 4 of 6, done — Approve saves, the page shows the list, and follow-up reminders have
a filter, a count badge, and a label on every card that needs one.** `GET /` serves the real page:
paste a customer enquiry, get a drafted reply, edit it, approve it (which persists the reviewed
enquiry — with whatever text the owner left in the draft box, edits included — to a local SQLite
database), copy it. Below the form, an **approved enquiries list** loads automatically and
refreshes itself right after every approval (or on demand with the "Refresh list" button), with
unanswerable-and-approved enquiries visually marked — a grey left border plus a pink
**"⚠ NEEDS FOLLOW-UP"** label right on the card — so they're hard to scroll past. A **"Show only
needs follow-up" toggle** filters that list down to exactly those unanswerable-but-approved
enquiries — the ones Reply Desk had no real answer for, so a human still needs to reply to the
customer for real — with a count badge showing how many are waiting. Set `ANTHROPIC_API_KEY` in `.env` and Reply Desk calls the real Claude API, constrained
by a system prompt to use only the owner's hours/prices/FAQs and to say "I don't know, flag for the
owner" instead of guessing. Leave the key unset (or if the Claude call fails for any reason) and it
falls back to the demo-mode keyword matcher — so the app always works, key or no key. The real-key
path is tested with a mocked Claude client only so far; a live smoke test
(`scripts/claude_smoke_test.py`) still needs to run once a real key is added — **the key hasn't
landed in `.env` yet**, so this is still unverified against the live API.

## What it does right now

- `GET /health` — confirms the service is up.
- `GET /` — the real page: an enquiry box, a "Draft reply" button, an editable draft box, "Approve"
  and "Copy to clipboard" buttons, and (new) an approved-enquiries list below the form that loads
  on page open, after every approval, and on a manual "Refresh list" click. "Approve" persists the
  reviewed enquiry (see `POST /enquiry/approve` below) instead of only updating the page.
- `POST /enquiry/approve` — takes the enquiry, the FINAL reply text (post-edit), and the draft's
  metadata (`matched`, `matched_field`, `mode`, `shop_name`), and saves it to
  `data/enquiries.db` (SQLite, gitignored, created automatically). Never re-runs the matcher —
  it trusts the text it's given, because that text may be the owner's edit, not the original draft.
- `GET /enquiries` — every approved enquiry, most recent first. Add `?unmatched_only=true` to get
  only the enquiries that were approved while flagged as "I don't know, ask the owner" — the
  follow-up reminders filter. The page's "Show only needs follow-up" toggle calls this directly.
- `POST /enquiry` — takes `{"enquiry": "..."}` and returns a drafted reply:
  ```json
  {
    "enquiry": "What are your opening hours?",
    "matched": true,
    "reply": "Our hours are:\nMonday: 8am - 6pm\n...",
    "matched_field": "hours",
    "shop_name": "Lagos Bloom Bakery (DEMO)",
    "mode": "demo"
  }
  ```
  `matched: false` means the enquiry isn't covered by the owner's info — `reply` explains that and
  flags it, instead of inventing an answer. That's the one rule this whole product exists for.
  `mode` is `"claude"` when the real API answered, `"demo"` when the keyword matcher did.

**Demo mode (no key needed):** the owner's info loads from `src/replydesk/data/owner_info.json` —
a made-up shop ("Lagos Bloom Bakery (DEMO)"), clearly labelled as fake at the top of the file. No
real customer or business data lives in this repo. Matching is simple keyword rules (hours/open/
close → hours, price/cost/how much → prices, word-overlap scoring → FAQs).

**Claude mode (needs `ANTHROPIC_API_KEY`):** `src/replydesk/claude_matcher.py` sends the owner's
info and the enquiry to Claude with a system prompt that says, in effect, "answer using ONLY this
information, and say so honestly if it isn't covered." Claude replies as JSON
(`{"matched": bool, "reply": "..."}`), which gets parsed into the same `DraftReply` shape the demo
matcher returns — so nothing else in the app needed to change. `src/replydesk/reply_service.py` is
the one place that decides which path runs: Claude when a key is set and the call succeeds, demo
otherwise (including as a safety fallback if a configured Claude call fails).

## Running it

```bash
pip install -r requirements-dev.txt   # prod deps + pytest for testing
uvicorn replydesk.main:app --reload --app-dir src
```

Open `http://127.0.0.1:8000/` for the real page (paste an enquiry, get a draft, edit it, approve,
copy), or hit the API directly:

```bash
curl http://127.0.0.1:8000/health

curl -X POST http://127.0.0.1:8000/enquiry \
  -H "Content-Type: application/json" \
  -d '{"enquiry": "What are your opening hours?"}'

curl -X POST http://127.0.0.1:8000/enquiry \
  -H "Content-Type: application/json" \
  -d '{"enquiry": "Do you sell wedding dresses?"}'
```

No `.env` needed to run demo mode. Copy `.env.example` to `.env` and add a real
`ANTHROPIC_API_KEY` to switch on the real Claude path.

## Testing

```bash
pip install -r requirements-dev.txt
pytest
```

56 tests, all passing: demo-matcher tests prove each enquiry type (hours, specific price, full
price list, two different FAQs) matches correctly, and — the one that matters most — that an
unanswerable enquiry comes back flagged, never guessed. The Claude-path tests mock the Anthropic
SDK client (no real network calls, no key needed, so CI stays green with zero setup) and cover a
15-enquiry corpus (10 answerable, 5 unanswerable) proving our prompt-building/JSON-parsing/
fallback code is correct *given* a certain Claude reply. They do **not** prove the real Claude API
actually refuses outside knowledge — only a real key can prove that. Once `ANTHROPIC_API_KEY` is
set, run `python scripts/claude_smoke_test.py` to replay the same 15 enquiries against the live
API and see real pass/fail for each one. The real page is checked (enquiry box, draft box,
approve/copy buttons, the real `/enquiry` endpoint, the approved-enquiries list container +
refresh button + the real `/enquiries` endpoint, the follow-up toggle button + count badge
+ the real `?unmatched_only=true` query param, and now the pink "NEEDS FOLLOW-UP" card label that
only shows for unmatched rows). `tests/test_storage.py` checks the database functions directly
(save, list, most-recent-first order, an unmatched enquiry with a null `matched_field`, and the
`unmatched_only` filter), and `tests/test_api.py` covers the `/enquiry/approve` and `/enquiries`
endpoints — including `/enquiries?unmatched_only=true` — plus a full draft-then-approve-then-list
test. Every storage test runs against a throwaway `tmp_path` database (`isolated_db` fixture in
`tests/conftest.py`), never the real one.

## Roadmap

| Week | Done when |
|---|---|
| 21–27 Dec | **Repo is up. Owner's info loads from a file, enquiry returns a drafted reply in demo mode. Tests pass. ✅** |
| 28 Dec–3 Jan | Real Claude replies that use only the owner's info, plus "I don't know, ask the owner". 15 test enquiries, 5 unanswerable 🔄 *(real Claude path + mocked tests done; live-key smoke test still pending the key)* |
| 4–10 Jan | **The page: paste an enquiry, edit the draft, approve, copy. ✅** |
| 11–17 Jan | **Enquiry list and follow-up reminders. ✅** *(done early: Approve persists to SQLite, `GET /enquiries` lists them live on the page, a "Show only needs follow-up" toggle + count badge filters to the enquiries that still need a real human reply, and every unmatched card now carries its own "⚠ NEEDS FOLLOW-UP" label so it can't be missed)* |
| 18–24 Jan | Live online with an access code and a spending limit. One real business owner tries it |
| 25–31 Jan | Fixes from that owner, README, demo video, launch |

Not in this version: a live WhatsApp connection, payments, automatic sending, or any customer-data
storage (that starts Week 4, and stays in a local database only).

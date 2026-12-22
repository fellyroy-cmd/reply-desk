# Reply Desk

Small businesses lose customers because enquiries wait — the owner is busy, asleep, or typing the
same answer again. Reply Desk drafts a reply to a customer enquiry using **only the business
owner's own information** (hours, prices, FAQs). If the answer isn't in there, it says so instead
of guessing — the owner approves every reply before it goes out.

**Status: Week 1 of 6 — repo is up, demo mode works.** No real AI call yet (that's Week 2). Tonight's
version matches an enquiry against a made-up shop's info using plain keyword rules, so the whole
thing runs with zero setup and no API key.

## What it does right now

- `GET /health` — confirms the service is up.
- `GET /` — a placeholder page (the real paste/edit/approve/copy page is Week 3).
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

**Demo mode:** the owner's info loads from `src/replydesk/data/owner_info.json` — a made-up shop
("Lagos Bloom Bakery (DEMO)"), clearly labelled as fake at the top of the file. No real customer or
business data lives in this repo. Matching is simple keyword rules tonight (hours/open/close →
hours, price/cost/how much → prices, word-overlap scoring → FAQs) — Week 2 swaps this for a real
Claude call that reads the same owner-info file, behind the exact same function signature, so
nothing calling it needs to change.

## Running it

```bash
pip install -r requirements-dev.txt   # prod deps + pytest for testing
uvicorn replydesk.main:app --reload --app-dir src
```

Open `http://127.0.0.1:8000/` for the placeholder page, or hit the API directly:

```bash
curl http://127.0.0.1:8000/health

curl -X POST http://127.0.0.1:8000/enquiry \
  -H "Content-Type: application/json" \
  -d '{"enquiry": "What are your opening hours?"}'

curl -X POST http://127.0.0.1:8000/enquiry \
  -H "Content-Type: application/json" \
  -d '{"enquiry": "Do you sell wedding dresses?"}'
```

No `.env` needed to run tonight's version — `.env.example` has the key Week 2 will need
(`ANTHROPIC_API_KEY`), unused until then.

## Testing

```bash
pip install -r requirements-dev.txt
pytest
```

14 tests, all passing: matcher tests prove each enquiry type (hours, specific price, full price
list, two different FAQs) matches correctly, and — the one that matters most — that an
unanswerable enquiry comes back flagged, never guessed. API tests prove the same thing through the
real HTTP layer, not just the matcher in isolation.

## Roadmap

| Week | Done when |
|---|---|
| 21–27 Dec | **Repo is up. Owner's info loads from a file, enquiry returns a drafted reply in demo mode. Tests pass. ✅** |
| 28 Dec–3 Jan | Real Claude replies that use only the owner's info, plus "I don't know, ask the owner". 15 test enquiries, 5 unanswerable |
| 4–10 Jan | The page: paste an enquiry, edit the draft, approve, copy |
| 11–17 Jan | Enquiry list and follow-up reminders |
| 18–24 Jan | Live online with an access code and a spending limit. One real business owner tries it |
| 25–31 Jan | Fixes from that owner, README, demo video, launch |

Not in this version: a live WhatsApp connection, payments, automatic sending, or any customer-data
storage (that starts Week 4, and stays in a local database only).

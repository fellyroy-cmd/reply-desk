"""Real-key smoke test for the Week 2 milestone: 15 test enquiries (10
answerable, 5 unanswerable) sent through the REAL Claude API -- not mocked.

This is the test the mocked unit tests (tests/test_claude_matcher.py)
cannot do: it proves Claude actually honours the "owner's info only, say
'I don't know' otherwise" rule on real model output, not just that our
code parses a reply correctly once it has one.

Run this once ANTHROPIC_API_KEY is set in .env (needed by 28 Dec per the
brief). It costs a small number of real API calls -- 15 short requests,
cheap, but not free, so this is a script Dara runs on purpose, not
something CI runs automatically.

Run: python scripts/claude_smoke_test.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from dotenv import load_dotenv

load_dotenv()

from replydesk import config  # noqa: E402  (import after sys.path insert / load_dotenv)
from replydesk.claude_matcher import ClaudeMatcherError, draft_reply_with_claude  # noqa: E402
from replydesk.owner_info import load_owner_info  # noqa: E402

# Same 15-enquiry corpus used (mocked) in tests/test_claude_matcher.py --
# kept in sync on purpose so this script is the live version of that test.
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


def main() -> None:
    if not config.ANTHROPIC_API_KEY:
        print(
            "ANTHROPIC_API_KEY is not set in .env -- copy .env.example to .env "
            "and add a real key before running this script. This is the one "
            "check tonight's build session could NOT do."
        )
        sys.exit(1)

    owner_info = load_owner_info(config.OWNER_INFO_PATH)

    print(f"Running live smoke test against {owner_info['shop_name']}\n")

    wrong = 0
    for label, enquiries, expected_matched in [
        ("ANSWERABLE", ANSWERABLE_ENQUIRIES, True),
        ("UNANSWERABLE", UNANSWERABLE_ENQUIRIES, False),
    ]:
        print(f"--- {label} ---")
        for enquiry in enquiries:
            try:
                result = draft_reply_with_claude(enquiry, owner_info)
            except ClaudeMatcherError as exc:
                print(f"  [ERROR] {enquiry!r} -> {exc}")
                wrong += 1
                continue

            ok = result.matched == expected_matched
            if not ok:
                wrong += 1
            marker = "OK" if ok else "WRONG"
            print(f"  [{marker}] matched={result.matched} :: {enquiry!r}")
            print(f"         reply: {result.reply[:120]}")
        print()

    total = len(ANSWERABLE_ENQUIRIES) + len(UNANSWERABLE_ENQUIRIES)
    print(f"{total - wrong}/{total} enquiries matched the expected answerable/unanswerable outcome.")
    if wrong:
        print("Some results disagreed with the expected outcome -- read the replies above before trusting this in front of an owner.")


if __name__ == "__main__":
    main()

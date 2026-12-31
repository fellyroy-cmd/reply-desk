"""Storage for approved enquiries -- the first increment of Week 4
("enquiry list and follow-up reminders").

Deliberately small: this stores an enquiry at the moment the owner approves
it, not the moment it's drafted. The page lets the owner edit the draft
before approving, so the text worth keeping is the edited one -- storing the
raw draft at /enquiry time would save text nobody actually reviewed, and
would need extra plumbing (hand an id back to the client, update it later)
for no benefit. "Approve" becomes the one place a reviewed enquiry actually
gets written down, which matches the brief's "the owner approves every
reply" rule with real storage behind it instead of a page-only flag.

Follow-up reminders build on the same table: an approved enquiry that was
never actually matched to the owner's info (matched=False) is exactly the
one that still needs a human to answer the customer for real.
`list_approved_enquiries(unmatched_only=True)` is that filter.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path

from . import config

_SCHEMA = """
CREATE TABLE IF NOT EXISTS enquiries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    enquiry TEXT NOT NULL,
    reply TEXT NOT NULL,
    matched INTEGER NOT NULL,
    matched_field TEXT,
    mode TEXT NOT NULL,
    shop_name TEXT NOT NULL,
    approved_at TEXT NOT NULL
)
"""


@dataclass
class StoredEnquiry:
    """One row from the enquiries table, as a plain Python object so callers
    (the API layer, tests) don't have to know sqlite3's row/tuple shape."""

    id: int
    enquiry: str
    reply: str
    matched: bool
    matched_field: str | None
    mode: str
    shop_name: str
    approved_at: str


def _connect() -> sqlite3.Connection:
    """Reads the db path fresh from config (which itself reads the env fresh)
    on every call, the same freshness pattern claude_matcher._read_api_key()
    and reply_service.get_draft_reply() already use -- a module-level
    connection captured at import time would mean tests can't point this at
    a throwaway tmp_path database, and would risk writing to the real
    default file during the test run.

    CREATE TABLE IF NOT EXISTS runs on every connect: cheap, and it means
    nothing has to remember to run a separate "init the database" step
    before the app or a test can use it -- the table just always exists by
    the time any query runs.
    """
    db_path: Path = config.enquiries_db_path()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.execute(_SCHEMA)
    return conn


def save_approved_enquiry(
    *,
    enquiry: str,
    reply: str,
    matched: bool,
    matched_field: str | None,
    mode: str,
    shop_name: str,
    approved_at: str,
) -> StoredEnquiry:
    """Persists one reviewed enquiry. Called only from the /enquiry/approve
    endpoint, with the owner's final (possibly edited) reply text -- this
    function trusts the text it's given and never re-runs the matcher."""
    conn = _connect()
    try:
        cursor = conn.execute(
            """
            INSERT INTO enquiries
                (enquiry, reply, matched, matched_field, mode, shop_name, approved_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (enquiry, reply, int(matched), matched_field, mode, shop_name, approved_at),
        )
        conn.commit()
        new_id = cursor.lastrowid
    finally:
        conn.close()

    return StoredEnquiry(
        id=new_id,
        enquiry=enquiry,
        reply=reply,
        matched=matched,
        matched_field=matched_field,
        mode=mode,
        shop_name=shop_name,
        approved_at=approved_at,
    )


def list_approved_enquiries(unmatched_only: bool = False) -> list[StoredEnquiry]:
    """Returns approved enquiries, most recently approved first.

    `unmatched_only=True` is the first real slice of "follow-up reminders":
    an enquiry that got approved with `matched=False` means Reply Desk had
    no real answer in the owner's info, flagged that honestly, and the
    owner approved sending the flag anyway -- that enquiry still needs a
    human to actually follow up with the customer. Matched enquiries never
    need this; the owner's info already answered them."""
    conn = _connect()
    try:
        query = """
            SELECT id, enquiry, reply, matched, matched_field, mode, shop_name, approved_at
            FROM enquiries
            {where}
            ORDER BY id DESC
        """.format(where="WHERE matched = 0" if unmatched_only else "")
        rows = conn.execute(query).fetchall()
    finally:
        conn.close()

    return [
        StoredEnquiry(
            id=row[0],
            enquiry=row[1],
            reply=row[2],
            matched=bool(row[3]),
            matched_field=row[4],
            mode=row[5],
            shop_name=row[6],
            approved_at=row[7],
        )
        for row in rows
    ]

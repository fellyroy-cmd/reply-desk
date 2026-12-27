"""Settings that should never be scattered through the codebase. Every value
here is read from the environment so there's exactly one place to change
behaviour -- no hunting through main.py or the matcher for a hardcoded path."""

import os
from pathlib import Path

# Repo root (two levels up from this file: src/replydesk/config.py -> repo root).
REPO_ROOT = Path(__file__).resolve().parents[2]

# Where the owner's shop info lives. Defaults to the built-in DEMO shop so the
# app runs with zero setup. A real deployment would point this at a real
# owner's file instead.
OWNER_INFO_PATH = Path(
    os.environ.get("OWNER_INFO_PATH", "src/replydesk/data/owner_info.json")
)
if not OWNER_INFO_PATH.is_absolute():
    OWNER_INFO_PATH = REPO_ROOT / OWNER_INFO_PATH

# Read fresh at call time in claude_matcher.py (os.environ.get, not this
# constant) -- a module-level constant like this one is captured once at
# import time, so a test that does monkeypatch.setenv("ANTHROPIC_API_KEY", ...)
# would never see it reflected here. Kept as a convenience default for
# anything that just wants to know "is a key configured" without caring about
# freshness (e.g. the dispatcher's demo/Claude choice at startup).
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")

# Where approved enquiries are stored (Week 4's storage seam). Read fresh at
# call time in storage.py, not captured here as a path object used directly
# -- the same freshness reason as ANTHROPIC_API_KEY above: tests need to
# monkeypatch this env var to point at a throwaway tmp_path database instead
# of ever touching the real one.
def enquiries_db_path() -> Path:
    raw = os.environ.get("ENQUIRIES_DB_PATH", "data/enquiries.db")
    path = Path(raw)
    if not path.is_absolute():
        path = REPO_ROOT / path
    return path

# Model id is swappable via env, never hardcoded elsewhere in the app --
# same convention Repurposer App uses.
MODEL = os.environ.get("MODEL", "claude-sonnet-5-5")

# A reply to one customer enquiry is short. Generous headroom for newer
# models that spend part of the budget on a thinking block before the answer.
MAX_TOKENS = 1024

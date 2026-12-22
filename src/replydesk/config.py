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

# Week 2 will read this to decide whether to call the real Claude API or stay
# in demo mode. Unset tonight -- nothing in this version calls it.
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")

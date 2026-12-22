"""Loads the owner's shop info from a JSON file and checks it has the shape
the matcher needs. Kept separate from the matcher so Week 2's real-Claude
mode can reuse the exact same loader -- the owner's info is loaded once,
the only thing that changes next week is what reads it."""

import json
from pathlib import Path
from typing import Any

REQUIRED_KEYS = {"shop_name", "hours", "prices", "faqs"}


class OwnerInfoError(Exception):
    """Raised when the owner-info file is missing or malformed. Fails loudly
    on startup rather than letting a broken file silently produce empty or
    wrong replies later."""


def load_owner_info(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise OwnerInfoError(f"Owner info file not found: {path}")

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise OwnerInfoError(f"Owner info file isn't valid JSON: {path} ({exc})") from exc

    if not isinstance(data, dict):
        raise OwnerInfoError(f"Owner info file must contain a JSON object: {path}")

    missing = REQUIRED_KEYS - data.keys()
    if missing:
        raise OwnerInfoError(
            f"Owner info file {path} is missing required field(s): {sorted(missing)}"
        )

    return data

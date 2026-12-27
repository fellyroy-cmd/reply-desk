import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from replydesk.main import app


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture
def isolated_db(tmp_path, monkeypatch):
    """Points ENQUIRIES_DB_PATH at a throwaway file for the duration of one
    test. storage.py reads this env var fresh on every call (see
    config.enquiries_db_path), so no test ever writes to the real
    data/enquiries.db the app uses outside of tests."""
    db_path = tmp_path / "enquiries.db"
    monkeypatch.setenv("ENQUIRIES_DB_PATH", str(db_path))
    return db_path


@pytest.fixture
def demo_owner_info() -> dict:
    """Loads the real DEMO shop file -- tests run against the actual data
    that ships in the repo, not a hand-rolled fixture that could drift from
    it."""
    path = Path(__file__).resolve().parents[1] / "src" / "replydesk" / "data" / "owner_info.json"
    return json.loads(path.read_text(encoding="utf-8"))

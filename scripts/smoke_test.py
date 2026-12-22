"""Manual smoke test: boots the real FastAPI app in-process (no network
socket, no separate server process -- avoids needing a long-running
background process for a one-off check) and sends real HTTP requests
through it via Starlette's TestClient, hitting the same code path a real
browser or curl would.

Run: python scripts/smoke_test.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from fastapi.testclient import TestClient
from replydesk.main import app

client = TestClient(app)

print("GET /health ->", client.get("/health").json())

matched = client.post("/enquiry", json={"enquiry": "What are your opening hours?"})
print("\nPOST /enquiry (hours question):")
print(matched.json())

no_match = client.post("/enquiry", json={"enquiry": "Do you sell wedding dresses?"})
print("\nPOST /enquiry (unanswerable question):")
print(no_match.json())

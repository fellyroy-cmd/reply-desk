"""FastAPI app. Endpoints: /, /health, /enquiry."""

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse

from . import config
from .models import EnquiryRequest, EnquiryResponse, HealthResponse
from .owner_info import OwnerInfoError, load_owner_info
from .reply_service import get_draft_reply

app = FastAPI(
    title="Reply Desk",
    description="Drafts customer enquiry replies using only the owner's own shop info.",
)

STATIC_DIR = Path(__file__).parent / "static"

# Loaded once at import time, not per-request -- the owner's info is a small
# file that doesn't change between requests, and failing fast here (instead
# of on the first /enquiry call) means a broken file is caught the moment
# the server starts, not when a customer happens to be waiting.
try:
    OWNER_INFO = load_owner_info(config.OWNER_INFO_PATH)
    OWNER_INFO_ERROR: str | None = None
except OwnerInfoError as exc:
    OWNER_INFO = None
    OWNER_INFO_ERROR = str(exc)


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return (STATIC_DIR / "index.html").read_text(encoding="utf-8")


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok")


@app.post("/enquiry", response_model=EnquiryResponse)
def enquiry(req: EnquiryRequest) -> EnquiryResponse:
    if OWNER_INFO is None:
        # Fails loudly instead of quietly drafting against nothing -- same
        # honesty rule Repurposer App uses for a missing API key.
        raise HTTPException(status_code=503, detail=f"Owner info unavailable: {OWNER_INFO_ERROR}")

    draft, mode = get_draft_reply(req.enquiry, OWNER_INFO)

    return EnquiryResponse(
        enquiry=req.enquiry,
        matched=draft.matched,
        reply=draft.reply,
        matched_field=draft.matched_field,
        shop_name=OWNER_INFO["shop_name"],
        mode=mode,
    )

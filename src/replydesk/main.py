"""FastAPI app. Endpoints: /, /health, /enquiry, /enquiry/approve, /enquiries."""

from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse

from . import config, storage
from .models import (
    ApprovedEnquiry,
    ApproveRequest,
    ApproveResponse,
    EnquiryListResponse,
    EnquiryRequest,
    EnquiryResponse,
    HealthResponse,
)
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


@app.post("/enquiry/approve", response_model=ApproveResponse)
def approve_enquiry(req: ApproveRequest) -> ApproveResponse:
    """Persists a reviewed enquiry. This is the actual seam between "Claude
    (or the demo matcher) drafted this" and "a human reviewed it and it's
    going to a customer" -- up to tonight, Approve only flipped a message on
    the page with no storage behind it. The request carries the owner's
    final reply text (possibly edited from the original draft); this
    endpoint trusts that text and does not re-run the matcher on it."""
    approved_at = datetime.now(timezone.utc).isoformat()

    stored = storage.save_approved_enquiry(
        enquiry=req.enquiry,
        reply=req.reply,
        matched=req.matched,
        matched_field=req.matched_field,
        mode=req.mode,
        shop_name=req.shop_name,
        approved_at=approved_at,
    )

    return ApproveResponse(
        status="approved",
        enquiry=ApprovedEnquiry(
            id=stored.id,
            enquiry=stored.enquiry,
            reply=stored.reply,
            matched=stored.matched,
            matched_field=stored.matched_field,
            mode=stored.mode,
            shop_name=stored.shop_name,
            approved_at=stored.approved_at,
        ),
    )


@app.get("/enquiries", response_model=EnquiryListResponse)
def list_enquiries(unmatched_only: bool = False) -> EnquiryListResponse:
    """Every approved enquiry, most recent first. `?unmatched_only=true` is
    the follow-up reminders filter: it returns only the enquiries that got
    approved while flagged as "I don't know, ask the owner" -- these are
    the ones a human still needs to actually answer."""
    stored = storage.list_approved_enquiries(unmatched_only=unmatched_only)
    return EnquiryListResponse(
        enquiries=[
            ApprovedEnquiry(
                id=row.id,
                enquiry=row.enquiry,
                reply=row.reply,
                matched=row.matched,
                matched_field=row.matched_field,
                mode=row.mode,
                shop_name=row.shop_name,
                approved_at=row.approved_at,
            )
            for row in stored
        ]
    )

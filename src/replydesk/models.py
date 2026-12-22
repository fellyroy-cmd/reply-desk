"""Request/response shapes for the API. Pydantic validates these on the way
in and out, so a malformed request fails with a clear 422 instead of a
confusing crash deeper in the code."""

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str


class EnquiryRequest(BaseModel):
    enquiry: str = Field(min_length=1, max_length=2000)


class EnquiryResponse(BaseModel):
    enquiry: str
    matched: bool
    reply: str
    matched_field: str | None
    shop_name: str
    mode: str  # "demo" tonight; "claude" from Week 2

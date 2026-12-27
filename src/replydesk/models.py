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


class ApproveRequest(BaseModel):
    """What the page sends when the owner hits Approve. Carries the FINAL
    reply text (the owner may have edited the draft before approving) --
    the server trusts this text as-is and never re-runs the matcher on it,
    because re-matching could silently overwrite an owner's edit with the
    original draft."""

    enquiry: str = Field(min_length=1, max_length=2000)
    reply: str = Field(min_length=1, max_length=4000)
    matched: bool
    matched_field: str | None = None
    mode: str
    shop_name: str = Field(min_length=1)


class ApprovedEnquiry(BaseModel):
    id: int
    enquiry: str
    reply: str
    matched: bool
    matched_field: str | None
    mode: str
    shop_name: str
    approved_at: str


class ApproveResponse(BaseModel):
    status: str
    enquiry: ApprovedEnquiry


class EnquiryListResponse(BaseModel):
    enquiries: list[ApprovedEnquiry]

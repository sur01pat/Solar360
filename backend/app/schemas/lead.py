from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field

LEAD_STATUSES = (
    "New",
    "Contacted",
    "Qualified",
    "Site Survey Scheduled",
    "Proposal Sent",
    "Won",
    "Lost",
)


class LeadCreate(BaseModel):
    customer_name: str = Field(min_length=1, max_length=255)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=30)
    location: str = Field(min_length=1)
    customer_type: str = Field(min_length=1, max_length=100)
    lead_source: str = Field(min_length=1, max_length=100)
    requirement_summary: str = Field(min_length=1)
    owner_user_id: UUID | None = None
    follow_up_date: date | None = None


class LeadResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    reference: str
    customer_name: str
    email: EmailStr | None
    phone: str | None
    location: str
    customer_type: str
    lead_source: str
    requirement_summary: str
    status: str
    owner_user_id: UUID
    follow_up_date: date | None
    created_at: datetime
    updated_at: datetime
    converted_customer_id: UUID | None = None


class LeadStatusUpdate(BaseModel):
    status: str


class LeadOwnerUpdate(BaseModel):
    owner_user_id: UUID


class LeadFollowUpUpdate(BaseModel):
    follow_up_date: date | None


class LeadNoteCreate(BaseModel):
    description: str = Field(min_length=1)


class LeadActivityResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    lead_id: UUID
    actor_user_id: UUID
    activity_type: str
    description: str
    created_at: datetime


class DuplicateLeadMatch(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    reference: str
    customer_name: str
    email: EmailStr | None
    phone: str | None
    status: str


class DuplicateCheckResponse(BaseModel):
    has_duplicates: bool
    matches: list[DuplicateLeadMatch]

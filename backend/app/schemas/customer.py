from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class LeadConversionRequest(BaseModel):
    customer_name: str = Field(min_length=1, max_length=255)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=30)
    billing_address: str | None = None
    site_address: str = Field(min_length=1)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)


class SiteResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    customer_id: UUID
    address: str
    latitude: float | None
    longitude: float | None
    attributes: dict
    created_at: datetime


class CustomerResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    email: EmailStr | None
    phone: str | None
    billing_address: str | None
    created_at: datetime


class CustomerDetailResponse(CustomerResponse):
    sites: list[SiteResponse]


class CustomerListResponse(CustomerResponse):
    site_count: int


class LeadConversionResponse(BaseModel):
    customer: CustomerResponse
    site: SiteResponse


class SiteCreate(BaseModel):
    address: str = Field(min_length=1)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)

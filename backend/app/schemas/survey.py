from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class SurveyCreate(BaseModel):
    site_id: UUID
    assigned_engineer_id: UUID
    scheduled_at: datetime | None = None


class SurveyDraftUpdate(BaseModel):
    roof_type: str | None = None
    usable_area: Decimal | None = Field(default=None, ge=0)
    dimensions: str | None = None
    orientation: str | None = None
    obstructions: str | None = None
    shading_observations: str | None = None
    electrical_infrastructure: str | None = None
    gps_latitude: float | None = Field(default=None, ge=-90, le=90)
    gps_longitude: float | None = Field(default=None, ge=-180, le=180)
    gps_accuracy_meters: float | None = Field(default=None, ge=0)
    gps_captured_at: datetime | None = None
    notes: str | None = None


class SurveyPhotoUploadRequest(BaseModel):
    file_name: str = Field(min_length=1, max_length=255)
    content_type: str = Field(min_length=1, max_length=100)
    file_size_bytes: int | None = Field(default=None, gt=0)


class SurveyPhotoResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    file_name: str
    content_type: str
    file_size_bytes: int | None


class SurveyActivityResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    actor_user_id: UUID
    activity_type: str
    description: str
    created_at: datetime


class SurveyResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: UUID
    site_id: UUID
    customer_name: str
    site_address: str
    site_latitude: float | None
    site_longitude: float | None
    assigned_engineer_id: UUID
    scheduled_at: datetime | None
    status: str
    roof_type: str | None
    usable_area: Decimal | None
    dimensions: str | None
    orientation: str | None
    obstructions: str | None
    shading_observations: str | None
    electrical_infrastructure: str | None
    gps_latitude: float | None
    gps_longitude: float | None
    gps_accuracy_meters: float | None
    gps_captured_at: datetime | None
    notes: str | None
    created_at: datetime
    updated_at: datetime
    photos: list[SurveyPhotoResponse] = Field(default_factory=list)
    activities: list[SurveyActivityResponse] = Field(default_factory=list)


class SurveyReturnRequest(BaseModel):
    comments: str = Field(min_length=1)


class SurveyPhotoUploadUrlResponse(BaseModel):
    upload_url: str
    s3_key: str
    expires_in: int


class SurveyPhotoRegisterRequest(BaseModel):
    s3_key: str = Field(min_length=1, max_length=1000)
    file_name: str = Field(min_length=1, max_length=255)
    content_type: str = Field(min_length=1, max_length=100)
    file_size_bytes: int | None = Field(default=None, gt=0)

class SurveyPhotoViewUrlResponse(BaseModel):
    view_url: str
    expires_in: int


class SurveySiteLookupResponse(BaseModel):
    id: UUID
    customer_name: str
    address: str
    latitude: float | None
    longitude: float | None


class SurveyEngineerLookupResponse(BaseModel):
    id: UUID
    email: str

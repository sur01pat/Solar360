from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class EquipmentAssetEntry(BaseModel):
    serial_number: str = Field(min_length=1, max_length=200)
    installation_date: date | None = None
    warranty_start_date: date | None = None
    warranty_end_date: date | None = None
    notes: str | None = None


class EquipmentAssetBulkCreate(BaseModel):
    assets: list[EquipmentAssetEntry] = Field(min_length=1)


class EquipmentAssetResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    serial_number: str
    installation_date: date | None
    warranty_start_date: date | None
    warranty_end_date: date | None
    status: str
    notes: str | None
    created_at: datetime
    updated_at: datetime

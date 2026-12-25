from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class DesignCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    design_notes: str | None = None
    panel_quantity: int = Field(gt=0)
    panel_wattage_wp: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
    dc_capacity_kwp: Decimal = Field(gt=0, max_digits=12, decimal_places=3)
    inverter_capacity_kw: Decimal | None = Field(
        default=None, gt=0, max_digits=12, decimal_places=3
    )


class DesignUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    design_notes: str | None = None
    panel_quantity: int | None = Field(default=None, gt=0)
    panel_wattage_wp: Decimal | None = Field(
        default=None, gt=0, max_digits=10, decimal_places=2
    )
    dc_capacity_kwp: Decimal | None = Field(
        default=None, gt=0, max_digits=12, decimal_places=3
    )
    inverter_capacity_kw: Decimal | None = Field(
        default=None, gt=0, max_digits=12, decimal_places=3
    )


class DesignResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: UUID
    project_id: UUID
    version: int
    title: str
    design_notes: str | None
    panel_quantity: int
    panel_wattage_wp: Decimal
    dc_capacity_kwp: Decimal
    inverter_capacity_kw: Decimal | None
    structural_clearance_confirmed: bool
    electrical_clearance_confirmed: bool
    status: str
    approved_by_user_id: UUID | None
    approved_at: datetime | None
    created_at: datetime
    updated_at: datetime


class DesignBomItemInput(BaseModel):
    material_id: UUID
    quantity: Decimal = Field(gt=0, max_digits=14, decimal_places=3)
    notes: str | None = None


class DesignBomItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    material_id: UUID
    line_number: int
    material_sku: str
    material_name: str
    unit_of_measure: str
    quantity: Decimal
    notes: str | None


class DesignAttachmentUploadRequest(BaseModel):
    file_name: str = Field(min_length=1, max_length=255)
    content_type: str = Field(min_length=1, max_length=100)
    attachment_type: Literal[
        "panel_layout", "structure_drawing", "electrical_diagram", "other"
    ]
    file_size_bytes: int | None = Field(default=None, gt=0, le=26214400)


class DesignAttachmentRegisterRequest(DesignAttachmentUploadRequest):
    s3_key: str = Field(min_length=1, max_length=1000)


class DesignAttachmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    file_name: str
    content_type: str
    attachment_type: str
    file_size_bytes: int | None


class DesignUploadUrlResponse(BaseModel):
    upload_url: str
    s3_key: str
    expires_in: int


class DesignViewUrlResponse(BaseModel):
    view_url: str
    expires_in: int


class DesignDetailResponse(BaseModel):
    design: DesignResponse
    attachments: list[DesignAttachmentResponse]
    bom_items: list[DesignBomItemResponse]
    versions: list[DesignResponse]


class DesignBomReplaceRequest(BaseModel):
    items: list[DesignBomItemInput] = Field(default_factory=list)


class DesignClearanceRequest(BaseModel):
    structural_clearance_confirmed: bool
    electrical_clearance_confirmed: bool

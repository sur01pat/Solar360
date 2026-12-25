import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import TenantScopedModel


class DesignRecord(TenantScopedModel):
    __tablename__ = "design_records"
    __table_args__ = (
        UniqueConstraint(
            "tenant_id",
            "project_id",
            "version",
            name="uq_design_records_project_version",
        ),
        CheckConstraint(
            "version >= 1",
            name="ck_design_records_version_positive",
        ),
        CheckConstraint(
            "panel_quantity > 0",
            name="ck_design_records_panel_quantity_positive",
        ),
        CheckConstraint(
            "panel_wattage_wp > 0",
            name="ck_design_records_panel_wattage_positive",
        ),
        CheckConstraint(
            "dc_capacity_kwp > 0",
            name="ck_design_records_dc_capacity_positive",
        ),
        CheckConstraint(
            "status IN ('Draft', 'Review', 'Approved')",
            name="ck_design_records_status",
        ),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("tenants.id"),
        nullable=False,
        index=True,
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id"),
        nullable=False,
        index=True,
    )
    version: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
    )
    title: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    design_notes: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    panel_quantity: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )
    panel_wattage_wp: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),
        nullable=False,
    )
    dc_capacity_kwp: Mapped[Decimal] = mapped_column(
        Numeric(12, 3),
        nullable=False,
    )
    inverter_capacity_kw: Mapped[Decimal | None] = mapped_column(
        Numeric(12, 3),
        nullable=True,
    )

    structural_clearance_confirmed: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default="false",
    )
    electrical_clearance_confirmed: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default="false",
    )

    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="Draft",
        server_default="Draft",
    )
    approved_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id"),
        nullable=True,
    )
    approved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )


class DesignAttachment(TenantScopedModel):
    __tablename__ = "design_attachments"

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("tenants.id"),
        nullable=False,
        index=True,
    )
    design_record_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("design_records.id"),
        nullable=False,
        index=True,
    )
    s3_key: Mapped[str] = mapped_column(
        String(1000),
        nullable=False,
        unique=True,
    )
    file_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    content_type: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )
    attachment_type: Mapped[str] = mapped_column(
        String(40),
        nullable=False,
    )
    file_size_bytes: Mapped[int | None] = mapped_column(
        nullable=True,
    )


class DesignBomItem(TenantScopedModel):
    __tablename__ = "design_bom_items"
    __table_args__ = (
        UniqueConstraint(
            "tenant_id",
            "design_record_id",
            "line_number",
            name="uq_design_bom_design_line",
        ),
        CheckConstraint(
            "quantity > 0",
            name="ck_design_bom_quantity_positive",
        ),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("tenants.id"),
        nullable=False,
        index=True,
    )
    design_record_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("design_records.id"),
        nullable=False,
        index=True,
    )
    material_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("materials.id"),
        nullable=False,
        index=True,
    )
    line_number: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    # Snapshot fields preserve the approved BoM if catalogue details change.
    material_sku: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )
    material_name: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
    )
    unit_of_measure: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )
    quantity: Mapped[Decimal] = mapped_column(
        Numeric(14, 3),
        nullable=False,
    )
    notes: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

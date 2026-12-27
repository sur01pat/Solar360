import uuid
from datetime import date

from sqlalchemy import (
    Date,
    ForeignKey,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import TenantScopedModel


class EquipmentAsset(TenantScopedModel):
    __tablename__ = "equipment_assets"
    __table_args__ = (
        UniqueConstraint(
            "tenant_id",
            "serial_number",
            name="uq_equipment_assets_tenant_serial",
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
    serial_number: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
    )
    installation_date: Mapped[date | None] = mapped_column(
        Date,
        nullable=True,
    )
    warranty_start_date: Mapped[date | None] = mapped_column(
        Date,
        nullable=True,
    )
    warranty_end_date: Mapped[date | None] = mapped_column(
        Date,
        nullable=True,
    )
    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="Installed",
    )
    notes: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

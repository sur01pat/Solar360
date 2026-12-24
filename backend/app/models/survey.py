import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Numeric,
    String,
    Text,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import TenantScopedModel


class Survey(TenantScopedModel):
    __tablename__ = "surveys"

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("tenants.id"),
        nullable=False,
        index=True,
    )

    site_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("sites.id"),
        nullable=False,
        index=True,
    )

    assigned_engineer_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id"),
        nullable=False,
        index=True,
    )

    scheduled_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    status: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="Scheduled",
    )

    roof_type: Mapped[str | None] = mapped_column(
        String(100), nullable=True
    )
    usable_area: Mapped[Decimal | None] = mapped_column(
        Numeric(12, 2), nullable=True
    )
    dimensions: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )
    orientation: Mapped[str | None] = mapped_column(
        String(100), nullable=True
    )
    obstructions: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )
    shading_observations: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )
    electrical_infrastructure: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )

    gps_latitude: Mapped[float | None] = mapped_column(nullable=True)
    gps_longitude: Mapped[float | None] = mapped_column(nullable=True)
    gps_accuracy_meters: Mapped[float | None] = mapped_column(
        nullable=True
    )
    gps_captured_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class SurveyPhoto(TenantScopedModel):
    __tablename__ = "survey_photos"

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("tenants.id"),
        nullable=False,
        index=True,
    )

    survey_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("surveys.id"),
        nullable=False,
        index=True,
    )

    s3_key: Mapped[str] = mapped_column(
        String(1000), nullable=False, unique=True
    )
    file_name: Mapped[str] = mapped_column(
        String(255), nullable=False
    )
    content_type: Mapped[str] = mapped_column(
        String(100), nullable=False
    )
    file_size_bytes: Mapped[int | None] = mapped_column(
        nullable=True
    )


class SurveyActivity(TenantScopedModel):
    __tablename__ = "survey_activities"

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("tenants.id"),
        nullable=False,
        index=True,
    )

    survey_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("surveys.id"),
        nullable=False,
        index=True,
    )

    actor_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id"),
        nullable=False,
    )

    activity_type: Mapped[str] = mapped_column(
        String(50), nullable=False
    )
    description: Mapped[str] = mapped_column(Text, nullable=False)

import csv
from datetime import UTC, date, datetime, time
from io import StringIO
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.customer import Customer
from app.models.inventory import Material
from app.models.lead import Lead
from app.models.project import Project
from app.models.proposal import Proposal
from app.models.survey import Survey

router = APIRouter(prefix="/api/v1/exports", tags=["CSV Exports"])

current_user_dependency = Depends(get_current_user)
db_dependency = Depends(get_db)

EXPORT_ROLES = {
    "leads": {"tenant_admin", "sales", "read_only"},
    "customers": {"tenant_admin", "sales", "read_only"},
    "projects": {"tenant_admin", "project_manager", "read_only", "sales"},
    "materials": {"tenant_admin", "project_manager", "read_only", "sales"},
    "proposals": {"tenant_admin", "sales", "read_only"},
    "surveys": {"tenant_admin", "project_manager", "survey_engineer"},
}

CSV_FIELDS = {
    "leads": [
        "reference", "customer_name", "email", "phone", "location",
        "customer_type", "lead_source", "requirement_summary",
        "status", "owner_user_id", "follow_up_date", "created_at",
    ],
    "customers": [
        "name", "email", "phone", "billing_address", "created_at",
    ],
    "projects": [
        "project_number", "name", "description", "status",
        "start_date", "target_completion_date", "actual_completion_date",
        "created_at",
    ],
    "materials": [
        "sku", "name", "category", "make", "model", "description",
        "unit_of_measure", "is_serialized", "warranty_months",
        "is_active", "created_at",
    ],
    "proposals": [
        "version", "status", "currency", "issue_date", "validity_date",
        "subtotal", "discount_total", "tax_total", "grand_total",
        "is_locked", "customer_comments", "created_at",
    ],
    "surveys": [
        "scheduled_at", "status", "roof_type", "usable_area",
        "dimensions", "orientation", "obstructions",
        "shading_observations", "electrical_infrastructure",
        "gps_latitude", "gps_longitude", "gps_accuracy_meters",
        "gps_captured_at", "notes", "created_at",
    ],
}

MODELS = {
    "leads": Lead,
    "customers": Customer,
    "projects": Project,
    "materials": Material,
    "proposals": Proposal,
    "surveys": Survey,
}


def safe_csv_value(value: Any) -> str:
    if value is None:
        return ""

    if isinstance(value, (datetime, date)):
        result = value.isoformat()
    else:
        result = str(value)

    # Prevent spreadsheet formula execution from untrusted cell values.
    if result.lstrip().startswith(("=", "+", "-", "@", "\t", "\r")):
        result = "'" + result

    return result


def create_csv(rows: list[Any], fields: list[str]) -> str:
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(fields)

    for row in rows:
        writer.writerow([
            safe_csv_value(getattr(row, field, None))
            for field in fields
        ])

    return output.getvalue()


@router.get("/{resource}")
async def export_csv(
    resource: str,
    status_filter: str | None = Query(default=None, alias="status"),
    owner_user_id: UUID | None = None,
    source: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    search: str | None = Query(default=None, max_length=150),
    current_user: dict[str, Any] = current_user_dependency,
    db: AsyncSession = db_dependency,
):
    if resource not in EXPORT_ROLES:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Unknown export resource",
        )

    if current_user["role"] not in EXPORT_ROLES[resource]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to export this resource",
        )

    if date_from and date_to and date_from > date_to:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="date_from cannot be later than date_to",
        )

    tenant_id = UUID(current_user["tenant_id"])
    model = MODELS[resource]

    query = select(model).where(model.tenant_id == tenant_id)

    if resource == "leads":
        if status_filter:
            query = query.where(Lead.status == status_filter)

        if owner_user_id:
            query = query.where(Lead.owner_user_id == owner_user_id)

        if source:
            query = query.where(Lead.lead_source == source)

        if date_from:
            start = datetime.combine(date_from, time.min, tzinfo=UTC)
            query = query.where(Lead.created_at >= start)

        if date_to:
            end = datetime.combine(date_to, time.max, tzinfo=UTC)
            query = query.where(Lead.created_at <= end)

        if search:
            term = f"%{search.strip()}%"
            query = query.where(
                or_(
                    Lead.customer_name.ilike(term),
                    Lead.email.ilike(term),
                    Lead.phone.ilike(term),
                )
            )

        query = query.order_by(Lead.created_at.desc())

    elif resource == "projects":
        if search:
            term = f"%{search.strip()}%"
            query = query.where(
                or_(
                    Project.name.ilike(term),
                    Project.project_number.ilike(term),
                )
            )

        query = query.order_by(Project.created_at.desc())

    elif resource == "surveys":
        if current_user["role"] == "survey_engineer":
            query = query.where(
                Survey.assigned_engineer_id == UUID(current_user["db_user_id"])
            )
        query = query.order_by(Survey.created_at.desc())

    else:
        query = query.order_by(model.created_at.desc())

    result = await db.execute(query)
    rows = list(result.scalars().all())

    content = create_csv(rows, CSV_FIELDS[resource])

    return StreamingResponse(
        iter([content]),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="solar360_{resource}.csv"',
            "Cache-Control": "no-store",
        },
    )

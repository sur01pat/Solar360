from datetime import date, timedelta
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import require_role
from app.models.customer import Customer
from app.models.equipment_asset import EquipmentAsset
from app.models.inventory import Material, StockBalance
from app.models.lead import Lead
from app.models.project import Milestone, Project, ProjectTask
from app.models.proposal import Proposal
from app.models.survey import Survey

router = APIRouter(prefix="/api/v1/dashboard", tags=["Dashboard"])

ALLOWED_ROLES = (
    "tenant_admin",
    "sales",
    "project_manager",
    "procurement",
    "survey_engineer",
    "design_engineer",
    "technician",
    "read_only",
)

current_user_dependency = Depends(require_role(*ALLOWED_ROLES))
db_dependency = Depends(get_db)


async def count_rows(
    db: AsyncSession,
    model: Any,
    tenant_id: UUID,
    *conditions: Any,
) -> int:
    query = select(func.count()).select_from(model).where(
        model.tenant_id == tenant_id,
        *conditions,
    )
    return int((await db.execute(query)).scalar_one())


async def grouped_status_counts(
    db: AsyncSession,
    model: Any,
    tenant_id: UUID,
    *conditions: Any,
) -> dict[str, int]:
    query = (
        select(model.status, func.count())
        .where(model.tenant_id == tenant_id, *conditions)
        .group_by(model.status)
    )
    rows = (await db.execute(query)).all()
    return {str(status): int(count) for status, count in rows}


async def get_warranty_alerts(
    db: AsyncSession,
    tenant_id: UUID,
) -> dict[str, Any]:
    today = date.today()
    alert_end = today + timedelta(days=30)

    query = (
        select(
            EquipmentAsset.id,
            EquipmentAsset.project_id,
            Project.name.label("project_name"),
            EquipmentAsset.serial_number,
            EquipmentAsset.warranty_end_date,
        )
        .join(
            Project,
            (Project.id == EquipmentAsset.project_id)
            & (Project.tenant_id == EquipmentAsset.tenant_id),
        )
        .where(
            EquipmentAsset.tenant_id == tenant_id,
            EquipmentAsset.warranty_end_date.is_not(None),
            EquipmentAsset.warranty_end_date <= alert_end,
        )
        .order_by(EquipmentAsset.warranty_end_date.asc())
    )

    rows = (await db.execute(query)).all()
    alerts = [
        {
            "id": str(row.id),
            "project_id": str(row.project_id),
            "project_name": row.project_name,
            "serial_number": row.serial_number,
            "warranty_end_date": row.warranty_end_date.isoformat(),
            "status": (
                "expired"
                if row.warranty_end_date < today
                else "expiring"
            ),
        }
        for row in rows
    ]

    return {
        "expired_count": sum(
            alert["status"] == "expired" for alert in alerts
        ),
        "expiring_count": sum(
            alert["status"] == "expiring" for alert in alerts
        ),
        "alerts": alerts,
    }


async def build_sales_dashboard(
    db: AsyncSession,
    tenant_id: UUID,
) -> dict[str, Any]:
    # Sales users retain tenant-wide lead visibility in this release.
    lead_statuses = await grouped_status_counts(db, Lead, tenant_id)
    proposal_statuses = await grouped_status_counts(
        db, Proposal, tenant_id
    )

    due_followups = await count_rows(
        db,
        Lead,
        tenant_id,
        Lead.follow_up_date.is_not(None),
        Lead.follow_up_date <= date.today(),
        Lead.status.not_in(["Won", "Lost"]),
    )

    proposal_value_query = select(
        func.coalesce(func.sum(Proposal.grand_total), 0)
    ).where(Proposal.tenant_id == tenant_id)

    proposal_value = (
        await db.execute(proposal_value_query)
    ).scalar_one()

    return {
        "metrics": [
            {"key": "leads", "label": "Total Leads",
             "value": sum(lead_statuses.values())},
            {"key": "followups_due", "label": "Follow-ups Due",
             "value": due_followups},
            {"key": "proposals", "label": "Total Proposals",
             "value": sum(proposal_statuses.values())},
            {"key": "proposal_value", "label": "Proposal Value",
             "value": str(proposal_value)},
        ],
        "lead_statuses": lead_statuses,
        "proposal_statuses": proposal_statuses,
    }


async def build_project_dashboard(
    db: AsyncSession,
    tenant_id: UUID,
    user_id: UUID,
) -> dict[str, Any]:
    assigned = Project.project_manager_id == user_id

    project_statuses = await grouped_status_counts(
        db, Project, tenant_id, assigned
    )

    project_ids_query = select(Project.id).where(
        Project.tenant_id == tenant_id,
        assigned,
    )
    project_ids = project_ids_query

    milestone_statuses = await grouped_status_counts(
        db,
        Milestone,
        tenant_id,
        Milestone.project_id.in_(project_ids),
    )

    task_statuses = await grouped_status_counts(
        db,
        ProjectTask,
        tenant_id,
        ProjectTask.project_id.in_(project_ids),
    )

    return {
        "metrics": [
            {"key": "projects", "label": "Assigned Projects",
             "value": sum(project_statuses.values())},
            {"key": "milestones", "label": "Milestones",
             "value": sum(milestone_statuses.values())},
            {"key": "tasks", "label": "Project Tasks",
             "value": sum(task_statuses.values())},
        ],
        "project_statuses": project_statuses,
        "milestone_statuses": milestone_statuses,
        "task_statuses": task_statuses,
    }


async def build_survey_dashboard(
    db: AsyncSession,
    tenant_id: UUID,
    user_id: UUID,
) -> dict[str, Any]:
    statuses = await grouped_status_counts(
        db,
        Survey,
        tenant_id,
        Survey.assigned_engineer_id == user_id,
    )

    return {
        "metrics": [
            {"key": "assigned_surveys", "label": "Assigned Surveys",
             "value": sum(statuses.values())},
        ],
        "survey_statuses": statuses,
    }


async def build_procurement_dashboard(
    db: AsyncSession,
    tenant_id: UUID,
) -> dict[str, Any]:
    material_count = await count_rows(
        db, Material, tenant_id, Material.is_active.is_(True)
    )

    stock_query = select(
        func.coalesce(func.sum(StockBalance.quantity_on_hand), 0),
        func.coalesce(func.sum(StockBalance.quantity_allocated), 0),
    ).where(StockBalance.tenant_id == tenant_id)

    stock_result = (await db.execute(stock_query)).one()

    return {
        "metrics": [
            {"key": "active_materials", "label": "Active Materials",
             "value": material_count},
            {"key": "stock_on_hand", "label": "Stock on Hand",
             "value": str(stock_result[0])},
            {"key": "stock_allocated", "label": "Stock Allocated",
             "value": str(stock_result[1])},
        ],
    }


async def build_overview_dashboard(
    db: AsyncSession,
    tenant_id: UUID,
) -> dict[str, Any]:
    lead_statuses = await grouped_status_counts(db, Lead, tenant_id)
    project_statuses = await grouped_status_counts(db, Project, tenant_id)
    proposal_statuses = await grouped_status_counts(db, Proposal, tenant_id)
    survey_statuses = await grouped_status_counts(db, Survey, tenant_id)

    return {
        "metrics": [
            {"key": "leads", "label": "Total Leads",
             "value": sum(lead_statuses.values())},
            {"key": "customers", "label": "Customers",
             "value": await count_rows(db, Customer, tenant_id)},
            {"key": "proposals", "label": "Proposals",
             "value": sum(proposal_statuses.values())},
            {"key": "projects", "label": "Projects",
             "value": sum(project_statuses.values())},
            {"key": "surveys", "label": "Surveys",
             "value": sum(survey_statuses.values())},
            {"key": "active_materials", "label": "Active Materials",
             "value": await count_rows(
                 db, Material, tenant_id, Material.is_active.is_(True)
             )},
        ],
        "lead_statuses": lead_statuses,
        "project_statuses": project_statuses,
        "proposal_statuses": proposal_statuses,
        "survey_statuses": survey_statuses,
    }


@router.get("")
async def get_dashboard(
    current_user: dict[str, Any] = current_user_dependency,
    db: AsyncSession = db_dependency,
) -> dict[str, Any]:
    tenant_id = UUID(current_user["tenant_id"])
    role = current_user["role"]

    if role == "sales":
        dashboard = await build_sales_dashboard(db, tenant_id)
    elif role == "project_manager":
        dashboard = await build_project_dashboard(
            db, tenant_id, UUID(current_user["db_user_id"])
        )
    elif role == "survey_engineer":
        dashboard = await build_survey_dashboard(
            db, tenant_id, UUID(current_user["db_user_id"])
        )
    elif role == "procurement":
        dashboard = await build_procurement_dashboard(db, tenant_id)
    elif role in ("tenant_admin", "read_only"):
        dashboard = await build_overview_dashboard(db, tenant_id)
    else:
        # Design engineers and technicians get their assigned task view.
        task_statuses = await grouped_status_counts(
            db,
            ProjectTask,
            tenant_id,
            ProjectTask.assigned_to_user_id
            == UUID(current_user["db_user_id"]),
        )
        dashboard = {
            "metrics": [
                {"key": "assigned_tasks", "label": "Assigned Tasks",
                 "value": sum(task_statuses.values())},
            ],
            "task_statuses": task_statuses,
        }

    dashboard["warranty_alerts"] = await get_warranty_alerts(
        db, tenant_id
    )

    return {
        "role": role,
        **dashboard,
    }

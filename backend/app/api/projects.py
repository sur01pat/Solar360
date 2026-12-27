from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import require_role
from app.models.tenant import Tenant
from sqlalchemy import select
from app.modules.projects import project_service
from app.modules.projects import equipment_asset_service
from app.schemas.equipment_asset import (
    EquipmentAssetBulkCreate,
    EquipmentAssetResponse,
)
from app.schemas.project import (
    MilestoneResponse,
    MilestoneUpdate,
    ProjectCreate,
    ProjectDetailResponse,
    ProjectListResponse,
    ProjectResponse,
    ProjectUpdate,
    ProjectTaskCreate,
    ProjectTaskResponse,
    ProjectTaskUpdate,
)

router = APIRouter(
    prefix="/api/v1/projects",
    tags=["Project Management"],
)

view_dependency = Depends(
    require_role("tenant_admin", "project_manager", "read_only", "sales")
)
manage_dependency = Depends(
    require_role("tenant_admin", "project_manager")
)
db_dependency = Depends(get_db)


@router.get("/templates")
async def list_milestone_templates(
    current_user: dict[str, Any] = view_dependency,
    db: AsyncSession = db_dependency,
):
    tenant_id = UUID(current_user["tenant_id"])
    result = await db.execute(
        select(Tenant).where(Tenant.id == tenant_id)
    )
    tenant = result.scalar_one_or_none()
    if tenant is None:
        return {}
    settings = tenant.settings or {}
    return settings.get("project", {}).get("milestone_templates", {})


@router.get("", response_model=list[ProjectListResponse])
async def list_projects(
    search: str | None = Query(default=None, max_length=150),
    current_user: dict[str, Any] = view_dependency,
    db: AsyncSession = db_dependency,
):
    tenant_id = UUID(current_user["tenant_id"])
    rows = await project_service.list_projects(db, tenant_id, search)
    return [
        {
            **row["project"].__dict__,
            "percent_complete": row["percent_complete"],
        }
        for row in rows
    ]


@router.post("", response_model=ProjectResponse, status_code=201)
async def create_project(
    payload: ProjectCreate,
    current_user: dict[str, Any] = manage_dependency,
    db: AsyncSession = db_dependency,
):
    tenant_id = UUID(current_user["tenant_id"])
    actor = await project_service.get_actor(db, current_user, tenant_id)
    return await project_service.create_project(
        db, tenant_id, actor, payload.model_dump()
    )


@router.get("/{project_id}", response_model=ProjectDetailResponse)
async def get_project(
    project_id: UUID,
    current_user: dict[str, Any] = view_dependency,
    db: AsyncSession = db_dependency,
):
    tenant_id = UUID(current_user["tenant_id"])
    result = await project_service.get_project_detail(
        db, project_id, tenant_id
    )
    project = result["project"]
    return {
        **project.__dict__,
        "percent_complete": result["percent_complete"],
        "milestones": [
            {
                **entry["milestone"].__dict__,
                "tasks": entry["tasks"],
            }
            for entry in result["milestones"]
        ],
    }


@router.patch("/{project_id}", response_model=ProjectResponse)
async def update_project(
    project_id: UUID,
    payload: ProjectUpdate,
    current_user: dict[str, Any] = manage_dependency,
    db: AsyncSession = db_dependency,
):
    tenant_id = UUID(current_user["tenant_id"])
    actor = await project_service.get_actor(db, current_user, tenant_id)
    return await project_service.update_project(
        db,
        project_id,
        tenant_id,
        actor,
        payload.model_dump(exclude_unset=True),
    )


@router.patch(
    "/{project_id}/milestones/{milestone_id}",
    response_model=MilestoneResponse,
)
async def update_milestone(
    project_id: UUID,
    milestone_id: UUID,
    payload: MilestoneUpdate,
    current_user: dict[str, Any] = manage_dependency,
    db: AsyncSession = db_dependency,
):
    tenant_id = UUID(current_user["tenant_id"])
    actor = await project_service.get_actor(db, current_user, tenant_id)
    return await project_service.update_milestone(
        db,
        project_id,
        milestone_id,
        tenant_id,
        actor,
        payload.model_dump(exclude_unset=True),
    )


@router.post(
    "/{project_id}/milestones/{milestone_id}/tasks",
    response_model=ProjectTaskResponse,
    status_code=201,
)
async def create_task(
    project_id: UUID,
    milestone_id: UUID,
    payload: ProjectTaskCreate,
    current_user: dict[str, Any] = manage_dependency,
    db: AsyncSession = db_dependency,
):
    tenant_id = UUID(current_user["tenant_id"])
    actor = await project_service.get_actor(db, current_user, tenant_id)
    return await project_service.create_task(
        db,
        project_id,
        milestone_id,
        tenant_id,
        actor,
        payload.model_dump(),
    )


@router.patch(
    "/{project_id}/tasks/{task_id}",
    response_model=ProjectTaskResponse,
)
async def update_task(
    project_id: UUID,
    task_id: UUID,
    payload: ProjectTaskUpdate,
    current_user: dict[str, Any] = manage_dependency,
    db: AsyncSession = db_dependency,
):
    tenant_id = UUID(current_user["tenant_id"])
    actor = await project_service.get_actor(db, current_user, tenant_id)
    return await project_service.update_task(
        db,
        project_id,
        task_id,
        tenant_id,
        actor,
        payload.model_dump(exclude_unset=True),
    )


@router.get(
    "/{project_id}/assets",
    response_model=list[EquipmentAssetResponse],
)
async def list_project_assets(
    project_id: UUID,
    current_user: dict[str, Any] = view_dependency,
    db: AsyncSession = db_dependency,
):
    tenant_id = UUID(current_user["tenant_id"])
    return await equipment_asset_service.list_project_assets(
        db, project_id, tenant_id
    )


@router.post(
    "/{project_id}/assets/bulk",
    response_model=list[EquipmentAssetResponse],
    status_code=201,
)
async def bulk_register_project_assets(
    project_id: UUID,
    payload: EquipmentAssetBulkCreate,
    current_user: dict[str, Any] = manage_dependency,
    db: AsyncSession = db_dependency,
):
    tenant_id = UUID(current_user["tenant_id"])
    actor = await project_service.get_actor(db, current_user, tenant_id)
    return await equipment_asset_service.bulk_register_assets(
        db,
        project_id,
        tenant_id,
        actor,
        payload.model_dump(),
    )

from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Customer, Milestone, Project, ProjectTask, User


MANAGEMENT_ROLES = {"tenant_admin", "project_manager"}
VIEW_ROLES = MANAGEMENT_ROLES | {"read_only", "sales"}
PROJECT_STATUSES = {"Planning", "In Progress", "On Hold", "Completed", "Commissioned"}
MILESTONE_STATUSES = {"Pending", "In Progress", "Complete", "Blocked"}
TASK_STATUSES = {"Pending", "In Progress", "Complete", "Blocked"}


def check_role(actor: User, allowed: set[str]) -> None:
    if actor.role not in allowed:
        raise HTTPException(403, "You are not authorized to perform this action")


async def get_actor(
    db: AsyncSession, current_user: dict[str, Any], tenant_id: UUID
) -> User:
    result = await db.execute(
        select(User).where(
            User.cognito_sub == current_user["id"],
            User.tenant_id == tenant_id,
            User.is_active.is_(True),
        )
    )
    actor = result.scalar_one_or_none()
    if actor is None:
        raise HTTPException(403, "Active user account not found")
    return actor


async def get_project(
    db: AsyncSession, project_id: UUID, tenant_id: UUID
) -> Project:
    result = await db.execute(
        select(Project).where(
            Project.id == project_id,
            Project.tenant_id == tenant_id,
        )
    )
    project = result.scalar_one_or_none()
    if project is None:
        raise HTTPException(404, "Project not found")
    return project


async def validate_project_manager(
    db: AsyncSession, user_id: UUID | None, tenant_id: UUID
) -> None:
    if user_id is None:
        return
    result = await db.execute(
        select(User).where(
            User.id == user_id,
            User.tenant_id == tenant_id,
            User.is_active.is_(True),
            User.role == "project_manager",
        )
    )
    if result.scalar_one_or_none() is None:
        raise HTTPException(400, "Project manager must be an active user in this tenant")


async def validate_assignee(
    db: AsyncSession, user_id: UUID | None, tenant_id: UUID
) -> None:
    if user_id is None:
        return
    result = await db.execute(
        select(User).where(
            User.id == user_id,
            User.tenant_id == tenant_id,
            User.is_active.is_(True),
        )
    )
    if result.scalar_one_or_none() is None:
        raise HTTPException(400, "Task assignee must be an active user in this tenant")


async def completion_percentage(
    db: AsyncSession, project_id: UUID, tenant_id: UUID
) -> float:
    milestones = await db.execute(
        select(Milestone.status).where(
            Milestone.project_id == project_id,
            Milestone.tenant_id == tenant_id,
        )
    )
    values = list(milestones.scalars().all())
    if not values:
        return 0.0
    return round(100 * sum(s == "Complete" for s in values) / len(values), 1)


async def list_projects(
    db: AsyncSession, tenant_id: UUID, search: str | None = None
) -> list[dict[str, Any]]:
    query = select(Project).where(Project.tenant_id == tenant_id)
    if search:
        term = f"%{search.strip()}%"
        query = query.where(
            Project.name.ilike(term)
            | Project.project_number.ilike(term)
        )
    result = await db.execute(query.order_by(Project.created_at.desc()))
    projects = list(result.scalars().all())
    return [
        {
            "project": project,
            "percent_complete": await completion_percentage(
                db, project.id, tenant_id
            ),
        }
        for project in projects
    ]


async def create_project(
    db: AsyncSession,
    tenant_id: UUID,
    actor: User,
    payload: dict[str, Any],
) -> Project:
    check_role(actor, MANAGEMENT_ROLES)

    customer_result = await db.execute(
        select(Customer).where(
            Customer.id == payload["customer_id"],
            Customer.tenant_id == tenant_id,
        )
    )
    if customer_result.scalar_one_or_none() is None:
        raise HTTPException(400, "Customer not found in this tenant")

    await validate_project_manager(
        db, payload.get("project_manager_id"), tenant_id
    )

    existing = await db.execute(
        select(Project.id).where(
            Project.tenant_id == tenant_id,
            Project.project_number == payload["project_number"],
        )
    )
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(409, "Project number already exists")

    template_name = payload.pop("milestone_template", None)
    project = Project(
        tenant_id=tenant_id,
        status="Planning",
        **payload,
    )
    db.add(project)
    await db.flush()

    if template_name:
        tenant_result = await db.execute(
            text("SELECT settings FROM tenants WHERE id = :tenant_id FOR UPDATE"),
            {"tenant_id": str(tenant_id)},
        )
        settings = tenant_result.scalar_one_or_none() or {}
        templates = settings.get("project", {}).get("milestone_templates", {})
        template = templates.get(template_name)
        if not isinstance(template, list):
            raise HTTPException(400, "Milestone template not found")

        for sequence, item in enumerate(template, start=1):
            db.add(
                Milestone(
                    tenant_id=tenant_id,
                    project_id=project.id,
                    name=item["name"],
                    description=item.get("description"),
                    sequence=item.get("sequence", sequence),
                    is_mandatory=item.get("is_mandatory", True),
                    status="Pending",
                )
            )

    await db.commit()
    await db.execute(
        text("SELECT set_config('app.current_tenant_id', :tenant_id, true)"),
        {"tenant_id": str(tenant_id)},
    )
    await db.refresh(project)
    return project


async def get_project_detail(
    db: AsyncSession, project_id: UUID, tenant_id: UUID
) -> dict[str, Any]:
    project = await get_project(db, project_id, tenant_id)
    milestone_result = await db.execute(
        select(Milestone)
        .where(
            Milestone.project_id == project_id,
            Milestone.tenant_id == tenant_id,
        )
        .order_by(Milestone.sequence)
    )
    milestones = list(milestone_result.scalars().all())

    detail = []
    for milestone in milestones:
        task_result = await db.execute(
            select(ProjectTask).where(
                ProjectTask.milestone_id == milestone.id,
                ProjectTask.project_id == project_id,
                ProjectTask.tenant_id == tenant_id,
            ).order_by(ProjectTask.created_at)
        )
        detail.append({
            "milestone": milestone,
            "tasks": list(task_result.scalars().all()),
        })

    return {
        "project": project,
        "percent_complete": await completion_percentage(
            db, project_id, tenant_id
        ),
        "milestones": detail,
    }


async def update_project(
    db: AsyncSession,
    project_id: UUID,
    tenant_id: UUID,
    actor: User,
    changes: dict[str, Any],
) -> Project:
    check_role(actor, MANAGEMENT_ROLES)
    project = await get_project(db, project_id, tenant_id)

    status = changes.get("status")
    if status is not None and status not in PROJECT_STATUSES:
        raise HTTPException(422, "Unsupported project status")

    if status == "Commissioned":
        result = await db.execute(
            select(Milestone.id).where(
                Milestone.project_id == project_id,
                Milestone.tenant_id == tenant_id,
                Milestone.is_mandatory.is_(True),
                Milestone.status != "Complete",
            ).limit(1)
        )
        if result.scalar_one_or_none() is not None:
            raise HTTPException(
                409,
                "Project cannot be commissioned until all mandatory milestones are complete",
            )

    if "project_manager_id" in changes:
        await validate_project_manager(
            db, changes["project_manager_id"], tenant_id
        )

    for key, value in changes.items():
        setattr(project, key, value)

    if status == "Completed" and project.actual_completion_date is None:
        project.actual_completion_date = datetime.now(timezone.utc).date()

    await db.commit()
    await db.execute(
        text("SELECT set_config('app.current_tenant_id', :tenant_id, true)"),
        {"tenant_id": str(tenant_id)},
    )
    await db.refresh(project)
    return project


async def update_milestone(
    db: AsyncSession,
    project_id: UUID,
    milestone_id: UUID,
    tenant_id: UUID,
    actor: User,
    changes: dict[str, Any],
) -> Milestone:
    check_role(actor, MANAGEMENT_ROLES)
    result = await db.execute(
        select(Milestone).where(
            Milestone.id == milestone_id,
            Milestone.project_id == project_id,
            Milestone.tenant_id == tenant_id,
        )
    )
    milestone = result.scalar_one_or_none()
    if milestone is None:
        raise HTTPException(404, "Milestone not found")

    status = changes.get("status")
    if status is not None and status not in MILESTONE_STATUSES:
        raise HTTPException(422, "Unsupported milestone status")

    if status == "Complete":
        pending_tasks = await db.execute(
            select(ProjectTask.id).where(
                ProjectTask.project_id == project_id,
                ProjectTask.milestone_id == milestone_id,
                ProjectTask.tenant_id == tenant_id,
                ProjectTask.status != "Complete",
            ).limit(1)
        )
        if pending_tasks.scalar_one_or_none() is not None:
            raise HTTPException(
                409,
                "All tasks must be Complete before completing this milestone",
            )

    for key, value in changes.items():
        setattr(milestone, key, value)

    if status == "Complete":
        milestone.completed_at = datetime.now(timezone.utc)
    elif status is not None:
        milestone.completed_at = None

    await db.commit()
    await db.execute(
        text("SELECT set_config('app.current_tenant_id', :tenant_id, true)"),
        {"tenant_id": str(tenant_id)},
    )
    await db.refresh(milestone)
    return milestone


async def create_task(
    db: AsyncSession,
    project_id: UUID,
    milestone_id: UUID,
    tenant_id: UUID,
    actor: User,
    payload: dict[str, Any],
) -> ProjectTask:
    check_role(actor, MANAGEMENT_ROLES)
    milestone_result = await db.execute(
        select(Milestone.id).where(
            Milestone.id == milestone_id,
            Milestone.project_id == project_id,
            Milestone.tenant_id == tenant_id,
        )
    )
    if milestone_result.scalar_one_or_none() is None:
        raise HTTPException(404, "Milestone not found")

    await validate_assignee(
        db, payload.get("assigned_to_user_id"), tenant_id
    )
    task = ProjectTask(
        tenant_id=tenant_id,
        project_id=project_id,
        milestone_id=milestone_id,
        **payload,
    )
    db.add(task)
    await db.commit()
    await db.execute(
        text("SELECT set_config('app.current_tenant_id', :tenant_id, true)"),
        {"tenant_id": str(tenant_id)},
    )
    await db.refresh(task)
    return task


async def update_task(
    db: AsyncSession,
    project_id: UUID,
    task_id: UUID,
    tenant_id: UUID,
    actor: User,
    changes: dict[str, Any],
) -> ProjectTask:
    check_role(actor, MANAGEMENT_ROLES)
    result = await db.execute(
        select(ProjectTask).where(
            ProjectTask.id == task_id,
            ProjectTask.project_id == project_id,
            ProjectTask.tenant_id == tenant_id,
        )
    )
    task = result.scalar_one_or_none()
    if task is None:
        raise HTTPException(404, "Task not found")

    if "assigned_to_user_id" in changes:
        await validate_assignee(
            db, changes["assigned_to_user_id"], tenant_id
        )

    status = changes.get("status")
    if status is not None and status not in TASK_STATUSES:
        raise HTTPException(422, "Unsupported task status")

    for key, value in changes.items():
        setattr(task, key, value)
    if status == "Complete":
        task.completed_at = datetime.now(timezone.utc)

    await db.commit()
    await db.execute(
        text("SELECT set_config('app.current_tenant_id', :tenant_id, true)"),
        {"tenant_id": str(tenant_id)},
    )
    await db.refresh(task)
    return task

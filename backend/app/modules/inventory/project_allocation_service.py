from decimal import Decimal
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Project, User
from app.models.inventory import (
    Material,
    MaterialSerial,
    ProjectStockAllocation,
    ProjectStockAllocationSerial,
    StockBalance,
    StockMovement,
    Warehouse,
)


VIEW_ROLES = {"tenant_admin", "project_manager", "read_only", "sales"}
MANAGE_ROLES = {"tenant_admin", "project_manager"}
CLOSED_PROJECT_STATUSES = {"Completed", "Commissioned"}


def _check_role(actor: User, allowed: set[str]) -> None:
    if actor.role not in allowed:
        raise HTTPException(403, "You are not authorized to perform this action")


async def _get_managed_project(
    db: AsyncSession,
    project_id: UUID,
    tenant_id: UUID,
    actor: User,
) -> Project:
    result = await db.execute(
        select(Project)
        .where(
            Project.id == project_id,
            Project.tenant_id == tenant_id,
        )
        .with_for_update()
    )
    project = result.scalar_one_or_none()

    if project is None:
        raise HTTPException(404, "Project not found")

    if (
        actor.role == "project_manager"
        and project.project_manager_id != actor.id
    ):
        raise HTTPException(403, "You can manage allocations only for your assigned projects")

    return project


async def _get_balance(
    db: AsyncSession,
    tenant_id: UUID,
    material_id: UUID,
    warehouse_id: UUID,
) -> StockBalance:
    result = await db.execute(
        select(StockBalance)
        .where(
            StockBalance.tenant_id == tenant_id,
            StockBalance.material_id == material_id,
            StockBalance.warehouse_id == warehouse_id,
        )
        .with_for_update()
    )
    balance = result.scalar_one_or_none()

    if balance is None:
        raise HTTPException(409, "No stock balance exists for this material and warehouse")

    return balance


def _remaining(allocation: ProjectStockAllocation) -> Decimal:
    return (
        allocation.quantity_allocated
        - allocation.quantity_issued
        - allocation.quantity_released
    )


def _update_status(allocation: ProjectStockAllocation) -> None:
    remaining = _remaining(allocation)

    if remaining == 0:
        allocation.status = (
            "Issued" if allocation.quantity_issued > 0 else "Released"
        )
    elif allocation.quantity_issued > 0:
        allocation.status = "Partially Issued"
    else:
        allocation.status = "Active"


async def _get_active_serial_links(
    db: AsyncSession,
    tenant_id: UUID,
    allocation_id: UUID,
    serial_ids: list[UUID],
) -> list[tuple[ProjectStockAllocationSerial, MaterialSerial]]:
    if not serial_ids or len(serial_ids) != len(set(serial_ids)):
        raise HTTPException(422, "Provide unique serial IDs")

    link_result = await db.execute(
        select(ProjectStockAllocationSerial)
        .where(
            ProjectStockAllocationSerial.tenant_id == tenant_id,
            ProjectStockAllocationSerial.allocation_id == allocation_id,
            ProjectStockAllocationSerial.material_serial_id.in_(serial_ids),
            ProjectStockAllocationSerial.status == "Allocated",
        )
        .with_for_update()
    )
    links = list(link_result.scalars().all())

    if len(links) != len(serial_ids):
        raise HTTPException(409, "One or more serials are not actively allocated to this allocation")

    serial_result = await db.execute(
        select(MaterialSerial)
        .where(
            MaterialSerial.tenant_id == tenant_id,
            MaterialSerial.id.in_(serial_ids),
        )
        .with_for_update()
    )
    serials = {serial.id: serial for serial in serial_result.scalars().all()}

    if len(serials) != len(serial_ids):
        raise HTTPException(409, "One or more serial records could not be found")

    return [(link, serials[link.material_serial_id]) for link in links]


async def create_project_stock_allocation(
    db: AsyncSession,
    tenant_id: UUID,
    actor: User,
    project_id: UUID,
    material_id: UUID,
    warehouse_id: UUID,
    quantity,
    serial_ids: list[UUID] | None = None,
) -> ProjectStockAllocation:
    _check_role(actor, MANAGE_ROLES)

    try:
        quantity = Decimal(str(quantity))
        serial_ids = serial_ids or []

        if not quantity.is_finite() or quantity <= 0:
            raise HTTPException(422, "Allocation quantity must be greater than zero")

        project = await _get_managed_project(
            db, project_id, tenant_id, actor
        )

        if project.status in CLOSED_PROJECT_STATUSES:
            raise HTTPException(409, "New allocations are not allowed for completed or commissioned projects")

        material_result = await db.execute(
            select(Material).where(
                Material.id == material_id,
                Material.tenant_id == tenant_id,
                Material.is_active.is_(True),
            )
        )
        material = material_result.scalar_one_or_none()

        if material is None:
            raise HTTPException(404, "Active material not found")

        warehouse_result = await db.execute(
            select(Warehouse).where(
                Warehouse.id == warehouse_id,
                Warehouse.tenant_id == tenant_id,
                Warehouse.is_active.is_(True),
            )
        )
        if warehouse_result.scalar_one_or_none() is None:
            raise HTTPException(404, "Active warehouse not found")

        if material.is_serialized:
            if (
                quantity != quantity.to_integral_value()
                or len(serial_ids) != int(quantity)
                or len(serial_ids) != len(set(serial_ids))
            ):
                raise HTTPException(
                    422,
                    "Serialized material requires one unique serial ID per allocated unit",
                )
        elif serial_ids:
            raise HTTPException(
                422,
                "Serial IDs are not allowed for non-serialized materials",
            )

        balance = await _get_balance(
            db, tenant_id, material_id, warehouse_id
        )

        available = balance.quantity_on_hand - balance.quantity_allocated
        if available < quantity:
            raise HTTPException(409, "Insufficient available stock")

        serials = []
        if material.is_serialized:
            serial_result = await db.execute(
                select(MaterialSerial)
                .where(
                    MaterialSerial.tenant_id == tenant_id,
                    MaterialSerial.id.in_(serial_ids),
                    MaterialSerial.material_id == material_id,
                    MaterialSerial.warehouse_id == warehouse_id,
                    MaterialSerial.status == "In Stock",
                )
                .with_for_update()
            )
            serials = list(serial_result.scalars().all())

            if len(serials) != len(serial_ids):
                raise HTTPException(
                    409,
                    "One or more serials are not available in the selected warehouse",
                )

        allocation = ProjectStockAllocation(
            tenant_id=tenant_id,
            project_id=project_id,
            material_id=material_id,
            warehouse_id=warehouse_id,
            quantity_allocated=quantity,
            quantity_issued=Decimal("0"),
            quantity_released=Decimal("0"),
            status="Active",
            performed_by_user_id=actor.id,
        )
        db.add(allocation)
        await db.flush()

        balance.quantity_allocated += quantity

        for serial in serials:
            serial.status = "Allocated"
            db.add(
                ProjectStockAllocationSerial(
                    tenant_id=tenant_id,
                    allocation_id=allocation.id,
                    material_serial_id=serial.id,
                    status="Allocated",
                )
            )

        await db.commit()
        await db.execute(
            text("SELECT set_config('app.current_tenant_id', :tenant_id, true)"),
            {"tenant_id": str(tenant_id)},
        )
        await db.refresh(allocation)
        return allocation

    except Exception:
        await db.rollback()
        raise


async def issue_project_stock_allocation(
    db: AsyncSession,
    tenant_id: UUID,
    actor: User,
    allocation_id: UUID,
    quantity,
    serial_ids: list[UUID] | None = None,
) -> ProjectStockAllocation:
    _check_role(actor, MANAGE_ROLES)

    try:
        quantity = Decimal(str(quantity))
        serial_ids = serial_ids or []

        if not quantity.is_finite() or quantity <= 0:
            raise HTTPException(422, "Issue quantity must be greater than zero")

        allocation_result = await db.execute(
            select(ProjectStockAllocation)
            .where(
                ProjectStockAllocation.id == allocation_id,
                ProjectStockAllocation.tenant_id == tenant_id,
            )
            .with_for_update()
        )
        allocation = allocation_result.scalar_one_or_none()

        if allocation is None:
            raise HTTPException(404, "Allocation not found")

        await _get_managed_project(
            db, allocation.project_id, tenant_id, actor
        )

        remaining = _remaining(allocation)
        if quantity > remaining:
            raise HTTPException(409, "Issue quantity exceeds remaining allocation")

        material_result = await db.execute(
            select(Material).where(
                Material.id == allocation.material_id,
                Material.tenant_id == tenant_id,
            )
        )
        material = material_result.scalar_one_or_none()

        if material is None:
            raise HTTPException(404, "Material not found")

        if material.is_serialized:
            if (
                quantity != quantity.to_integral_value()
                or len(serial_ids) != int(quantity)
            ):
                raise HTTPException(
                    422,
                    "Serialized issue requires one serial ID per issued unit",
                )
            serial_links = await _get_active_serial_links(
                db, tenant_id, allocation.id, serial_ids
            )
        else:
            if serial_ids:
                raise HTTPException(422, "Serial IDs are not allowed for non-serialized materials")
            serial_links = []

        balance = await _get_balance(
            db,
            tenant_id,
            allocation.material_id,
            allocation.warehouse_id,
        )

        if (
            balance.quantity_allocated < quantity
            or balance.quantity_on_hand < quantity
        ):
            raise HTTPException(409, "Stock balance is insufficient for this issue")

        balance.quantity_allocated -= quantity
        balance.quantity_on_hand -= quantity
        allocation.quantity_issued += quantity

        for link, serial in serial_links:
            link.status = "Issued"
            serial.status = "Issued"
            serial.warehouse_id = None

            db.add(
                StockMovement(
                    tenant_id=tenant_id,
                    material_id=allocation.material_id,
                    source_warehouse_id=allocation.warehouse_id,
                    serial_id=serial.id,
                    movement_type="project_issue",
                    quantity=Decimal("1"),
                    reference=f"Allocation {allocation.id}",
                    notes=f"Project {allocation.project_id}",
                    performed_by_user_id=actor.id,
                )
            )

        if not material.is_serialized:
            db.add(
                StockMovement(
                    tenant_id=tenant_id,
                    material_id=allocation.material_id,
                    source_warehouse_id=allocation.warehouse_id,
                    movement_type="project_issue",
                    quantity=quantity,
                    reference=f"Allocation {allocation.id}",
                    notes=f"Project {allocation.project_id}",
                    performed_by_user_id=actor.id,
                )
            )

        _update_status(allocation)
        await db.commit()
        await db.execute(
            text("SELECT set_config('app.current_tenant_id', :tenant_id, true)"),
            {"tenant_id": str(tenant_id)},
        )
        await db.refresh(allocation)
        return allocation

    except Exception:
        await db.rollback()
        raise


async def release_project_stock_allocation(
    db: AsyncSession,
    tenant_id: UUID,
    actor: User,
    allocation_id: UUID,
    quantity,
    serial_ids: list[UUID] | None = None,
) -> ProjectStockAllocation:
    _check_role(actor, MANAGE_ROLES)

    try:
        quantity = Decimal(str(quantity))
        serial_ids = serial_ids or []

        if not quantity.is_finite() or quantity <= 0:
            raise HTTPException(422, "Release quantity must be greater than zero")

        allocation_result = await db.execute(
            select(ProjectStockAllocation)
            .where(
                ProjectStockAllocation.id == allocation_id,
                ProjectStockAllocation.tenant_id == tenant_id,
            )
            .with_for_update()
        )
        allocation = allocation_result.scalar_one_or_none()

        if allocation is None:
            raise HTTPException(404, "Allocation not found")

        await _get_managed_project(
            db, allocation.project_id, tenant_id, actor
        )

        if quantity > _remaining(allocation):
            raise HTTPException(409, "Release quantity exceeds remaining allocation")

        material_result = await db.execute(
            select(Material).where(
                Material.id == allocation.material_id,
                Material.tenant_id == tenant_id,
            )
        )
        material = material_result.scalar_one_or_none()

        if material is None:
            raise HTTPException(404, "Material not found")

        if material.is_serialized:
            if (
                quantity != quantity.to_integral_value()
                or len(serial_ids) != int(quantity)
            ):
                raise HTTPException(
                    422,
                    "Serialized release requires one serial ID per released unit",
                )
            serial_links = await _get_active_serial_links(
                db, tenant_id, allocation.id, serial_ids
            )
        else:
            if serial_ids:
                raise HTTPException(422, "Serial IDs are not allowed for non-serialized materials")
            serial_links = []

        balance = await _get_balance(
            db,
            tenant_id,
            allocation.material_id,
            allocation.warehouse_id,
        )

        if balance.quantity_allocated < quantity:
            raise HTTPException(409, "Allocated stock balance is insufficient for this release")

        balance.quantity_allocated -= quantity
        allocation.quantity_released += quantity

        for link, serial in serial_links:
            link.status = "Released"
            serial.status = "In Stock"
            # The serial remains in its original warehouse.

        _update_status(allocation)
        await db.commit()
        await db.execute(
            text("SELECT set_config('app.current_tenant_id', :tenant_id, true)"),
            {"tenant_id": str(tenant_id)},
        )
        await db.refresh(allocation)
        return allocation

    except Exception:
        await db.rollback()
        raise


async def list_project_stock_allocations(
    db: AsyncSession,
    tenant_id: UUID,
    actor: User,
    project_id: UUID | None = None,
) -> list[ProjectStockAllocation]:
    _check_role(actor, VIEW_ROLES)

    query = select(ProjectStockAllocation).where(
        ProjectStockAllocation.tenant_id == tenant_id
    )

    if project_id is not None:
        project_result = await db.execute(
            select(Project).where(
                Project.id == project_id,
                Project.tenant_id == tenant_id,
            )
        )
        if project_result.scalar_one_or_none() is None:
            raise HTTPException(404, "Project not found")

        query = query.where(ProjectStockAllocation.project_id == project_id)

    result = await db.execute(
        query.order_by(ProjectStockAllocation.created_at.desc())
    )
    allocations = list(result.scalars().all())

    if allocations:
        allocation_ids = [allocation.id for allocation in allocations]
        serial_result = await db.execute(
            select(ProjectStockAllocationSerial).where(
                ProjectStockAllocationSerial.tenant_id == tenant_id,
                ProjectStockAllocationSerial.allocation_id.in_(allocation_ids),
                ProjectStockAllocationSerial.status == "Allocated",
            )
        )

        serial_ids_by_allocation: dict[UUID, list[UUID]] = {}
        for link in serial_result.scalars().all():
            serial_ids_by_allocation.setdefault(
                link.allocation_id, []
            ).append(link.material_serial_id)

        for allocation in allocations:
            allocation.serial_ids = serial_ids_by_allocation.get(
                allocation.id, []
            )

    return allocations

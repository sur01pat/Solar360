from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import require_role
from app.modules.inventory import inventory_service
from app.schemas.inventory import (
    MaterialCreate,
    MaterialResponse,
    MaterialSerialResponse,
    StockMovementCreate,
    StockMovementResponse,
    StockBalanceResponse,
    WarehouseCreate,
    WarehouseResponse,
)

router = APIRouter(
    prefix="/api/v1/inventory",
    tags=["Inventory Management"],
)

view_roles = (
    "tenant_admin",
    "project_manager",
    "read_only",
    "sales",
)

view_dependency = Depends(require_role(*view_roles))
admin_dependency = Depends(require_role("tenant_admin"))
db_dependency = Depends(get_db)


@router.get(
    "/warehouses",
    response_model=list[WarehouseResponse],
)
async def list_warehouses(
    current_user: dict[str, Any] = view_dependency,
    db: AsyncSession = db_dependency,
):
    tenant_id = UUID(current_user["tenant_id"])
    return await inventory_service.list_warehouses(
        db, tenant_id, current_user["role"]
    )


@router.post(
    "/warehouses",
    response_model=WarehouseResponse,
    status_code=201,
)
async def create_warehouse(
    payload: WarehouseCreate,
    current_user: dict[str, Any] = admin_dependency,
    db: AsyncSession = db_dependency,
):
    tenant_id = UUID(current_user["tenant_id"])
    return await inventory_service.create_warehouse(
        db=db,
        tenant_id=tenant_id,
        actor_role=current_user["role"],
        name=payload.name,
        address=payload.address,
        is_default=payload.is_default,
    )


@router.get(
    "/materials",
    response_model=list[MaterialResponse],
)
async def list_materials(
    current_user: dict[str, Any] = view_dependency,
    db: AsyncSession = db_dependency,
):
    tenant_id = UUID(current_user["tenant_id"])
    return await inventory_service.list_materials(
        db, tenant_id, current_user["role"]
    )


@router.post(
    "/materials",
    response_model=MaterialResponse,
    status_code=201,
)
async def create_material(
    payload: MaterialCreate,
    current_user: dict[str, Any] = admin_dependency,
    db: AsyncSession = db_dependency,
):
    tenant_id = UUID(current_user["tenant_id"])
    return await inventory_service.create_material(
        db=db,
        tenant_id=tenant_id,
        actor_role=current_user["role"],
        payload=payload.model_dump(),
    )



@router.post(
    "/receipts",
    response_model=StockMovementResponse,
    status_code=201,
)
async def receive_goods(
    payload: StockMovementCreate,
    current_user: dict[str, Any] = admin_dependency,
    db: AsyncSession = db_dependency,
):
    if payload.movement_type != "receipt":
        from fastapi import HTTPException
        raise HTTPException(422, "Movement type must be receipt")

    return await inventory_service.receive_goods(
        db=db,
        tenant_id=UUID(current_user["tenant_id"]),
        actor_role=current_user["role"],
        performed_by_user_id=UUID(current_user["db_user_id"]),
        material_id=payload.material_id,
        destination_warehouse_id=payload.destination_warehouse_id,
        quantity=payload.quantity,
        serial_numbers=payload.serial_numbers,
        reference=payload.reference,
        notes=payload.notes,
    )


@router.post(
    "/movements",
    response_model=StockMovementResponse,
    status_code=201,
)
async def create_stock_movement(
    payload: StockMovementCreate,
    current_user: dict[str, Any] = admin_dependency,
    db: AsyncSession = db_dependency,
):
    if payload.movement_type not in {"issue", "transfer"}:
        from fastapi import HTTPException
        raise HTTPException(422, "Movement type must be issue or transfer")

    return await inventory_service.process_stock_movement(
        db=db,
        tenant_id=UUID(current_user["tenant_id"]),
        actor_role=current_user["role"],
        performed_by_user_id=UUID(current_user["db_user_id"]),
        payload=payload.model_dump(),
    )


@router.get(
    "/stock-balances",
    response_model=list[StockBalanceResponse],
)
async def list_stock_balances(
    current_user: dict[str, Any] = view_dependency,
    db: AsyncSession = db_dependency,
):
    return await inventory_service.list_stock_balances(
        db, UUID(current_user["tenant_id"]), current_user["role"]
    )


@router.get(
    "/serials",
    response_model=list[MaterialSerialResponse],
)
async def list_material_serials(
    current_user: dict[str, Any] = view_dependency,
    db: AsyncSession = db_dependency,
):
    return await inventory_service.list_material_serials(
        db, UUID(current_user["tenant_id"]), current_user["role"]
    )


@router.get(
    "/movements",
    response_model=list[StockMovementResponse],
)
async def list_stock_movements(
    current_user: dict[str, Any] = view_dependency,
    db: AsyncSession = db_dependency,
):
    return await inventory_service.list_stock_movements(
        db, UUID(current_user["tenant_id"]), current_user["role"]
    )

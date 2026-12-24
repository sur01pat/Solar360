from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.inventory import (
    Material, MaterialSerial, StockBalance, StockMovement, Warehouse,
    Supplier, SupplierItem,
)


ADMIN_ROLES = {"tenant_admin"}
WAREHOUSE_VIEW_ROLES = {
    "tenant_admin", "project_manager", "read_only", "sales"
}
MATERIAL_VIEW_ROLES = {
    "tenant_admin", "project_manager", "read_only", "sales"
}


def check_role(actor_role: str, allowed_roles: set[str]) -> None:
    if actor_role not in allowed_roles:
        raise HTTPException(403, "You are not authorized to perform this action")


async def list_warehouses(
    db: AsyncSession, tenant_id: UUID, actor_role: str
) -> list[Warehouse]:
    check_role(actor_role, WAREHOUSE_VIEW_ROLES)
    result = await db.execute(
        select(Warehouse)
        .where(
            Warehouse.tenant_id == tenant_id,
            Warehouse.is_active.is_(True),
        )
        .order_by(Warehouse.name)
    )
    return list(result.scalars().all())


async def create_warehouse(
    db: AsyncSession,
    tenant_id: UUID,
    actor_role: str,
    name: str,
    address: str | None,
    is_default: bool,
) -> Warehouse:
    check_role(actor_role, ADMIN_ROLES)

    existing = await db.execute(
        select(Warehouse).where(
            Warehouse.tenant_id == tenant_id,
            Warehouse.name == name,
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(409, "Warehouse name already exists")

    existing_warehouses = await db.execute(
        select(Warehouse).where(Warehouse.tenant_id == tenant_id)
    )
    has_warehouses = existing_warehouses.scalars().first() is not None

    # The first warehouse for a tenant must always be the default.
    is_default = is_default or not has_warehouses

    if is_default:
        defaults = await db.execute(
            select(Warehouse).where(
                Warehouse.tenant_id == tenant_id,
                Warehouse.is_default.is_(True),
            )
        )
        for warehouse in defaults.scalars().all():
            warehouse.is_default = False

    warehouse = Warehouse(
        tenant_id=tenant_id,
        name=name,
        address=address,
        is_default=is_default,
    )
    db.add(warehouse)
    await db.commit()
    await db.execute(
        text("SELECT set_config('app.current_tenant_id', :tenant_id, true)"),
        {"tenant_id": str(tenant_id)},
    )
    await db.refresh(warehouse)
    return warehouse


async def list_materials(
    db: AsyncSession, tenant_id: UUID, actor_role: str
) -> list[Material]:
    check_role(actor_role, MATERIAL_VIEW_ROLES)
    result = await db.execute(
        select(Material)
        .where(
            Material.tenant_id == tenant_id,
            Material.is_active.is_(True),
        )
        .order_by(Material.name)
    )
    return list(result.scalars().all())


async def create_material(
    db: AsyncSession,
    tenant_id: UUID,
    actor_role: str,
    payload: dict,
) -> Material:
    check_role(actor_role, ADMIN_ROLES)

    existing = await db.execute(
        select(Material).where(
            Material.tenant_id == tenant_id,
            Material.sku == payload["sku"],
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(409, "Material SKU already exists")

    material = Material(tenant_id=tenant_id, **payload)
    db.add(material)
    await db.commit()
    await db.execute(
        text("SELECT set_config('app.current_tenant_id', :tenant_id, true)"),
        {"tenant_id": str(tenant_id)},
    )
    await db.refresh(material)
    return material


async def receive_goods(
    db: AsyncSession,
    tenant_id: UUID,
    actor_role: str,
    performed_by_user_id: UUID,
    material_id: UUID,
    destination_warehouse_id: UUID,
    quantity,
    serial_numbers: list[str],
    reference: str | None,
    notes: str | None,
) -> StockMovement:
    from datetime import date
    from calendar import monthrange
    from decimal import Decimal


    check_role(actor_role, ADMIN_ROLES)

    try:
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
                Warehouse.id == destination_warehouse_id,
                Warehouse.tenant_id == tenant_id,
                Warehouse.is_active.is_(True),
            )
        )
        warehouse = warehouse_result.scalar_one_or_none()
        if warehouse is None:
            raise HTTPException(404, "Active destination warehouse not found")

        quantity = Decimal(str(quantity))
        if quantity <= 0:
            raise HTTPException(422, "Quantity must be greater than zero")

        if material.is_serialized:
            if (
                quantity != quantity.to_integral_value()
                or len(serial_numbers) != int(quantity)
                or not serial_numbers
            ):
                raise HTTPException(
                    422,
                    "Serialised material requires one serial number per unit",
                )
        elif serial_numbers:
            raise HTTPException(
                422,
                "Serial numbers are not allowed for non-serialised material",
            )

        if serial_numbers:
            existing_serials = await db.execute(
                select(MaterialSerial.serial_number).where(
                    MaterialSerial.tenant_id == tenant_id,
                    MaterialSerial.serial_number.in_(serial_numbers),
                )
            )
            if existing_serials.scalars().first() is not None:
                raise HTTPException(409, "One or more serial numbers already exist")

        balance_result = await db.execute(
            select(StockBalance)
            .where(
                StockBalance.tenant_id == tenant_id,
                StockBalance.material_id == material_id,
                StockBalance.warehouse_id == destination_warehouse_id,
            )
            .with_for_update()
        )
        balance = balance_result.scalar_one_or_none()

        if balance is None:
            balance = StockBalance(
                tenant_id=tenant_id,
                material_id=material_id,
                warehouse_id=destination_warehouse_id,
                quantity_on_hand=Decimal("0"),
                quantity_allocated=Decimal("0"),
            )
            db.add(balance)
            await db.flush()

        balance.quantity_on_hand += quantity

        today = date.today()
        warranty_end = None
        if material.warranty_months:
            month_index = today.month - 1 + material.warranty_months
            year = today.year + month_index // 12
            month = month_index % 12 + 1
            day = min(today.day, monthrange(year, month)[1])
            warranty_end = date(year, month, day)

        for serial_number in serial_numbers:
            db.add(
                MaterialSerial(
                    tenant_id=tenant_id,
                    material_id=material_id,
                    warehouse_id=destination_warehouse_id,
                    serial_number=serial_number,
                    warranty_start_date=today if material.warranty_months else None,
                    warranty_end_date=warranty_end,
                    status="In Stock",
                )
            )

        movement = StockMovement(
            tenant_id=tenant_id,
            material_id=material_id,
            destination_warehouse_id=destination_warehouse_id,
            movement_type="receipt",
            quantity=quantity,
            reference=reference,
            notes=notes,
            performed_by_user_id=performed_by_user_id,
        )
        db.add(movement)
        await db.commit()

        await db.execute(
            text("SELECT set_config('app.current_tenant_id', :tenant_id, true)"),
            {"tenant_id": str(tenant_id)},
        )
        await db.refresh(movement)
        return movement

    except Exception:
        await db.rollback()
        raise


async def list_stock_balances(
    db: AsyncSession, tenant_id: UUID, actor_role: str
) -> list[StockBalance]:
    check_role(actor_role, WAREHOUSE_VIEW_ROLES)
    result = await db.execute(
        select(StockBalance)
        .where(StockBalance.tenant_id == tenant_id)
        .order_by(StockBalance.created_at.desc())
    )
    return list(result.scalars().all())


async def list_material_serials(
    db: AsyncSession, tenant_id: UUID, actor_role: str
) -> list[MaterialSerial]:
    check_role(actor_role, WAREHOUSE_VIEW_ROLES)
    result = await db.execute(
        select(MaterialSerial)
        .where(MaterialSerial.tenant_id == tenant_id)
        .order_by(MaterialSerial.serial_number)
    )
    return list(result.scalars().all())


async def list_stock_movements(
    db: AsyncSession, tenant_id: UUID, actor_role: str
) -> list[StockMovement]:
    check_role(actor_role, WAREHOUSE_VIEW_ROLES)
    result = await db.execute(
        select(StockMovement)
        .where(StockMovement.tenant_id == tenant_id)
        .order_by(StockMovement.created_at.desc())
    )
    return list(result.scalars().all())


async def process_stock_movement(
    db: AsyncSession,
    tenant_id: UUID,
    actor_role: str,
    performed_by_user_id: UUID,
    payload: dict,
) -> StockMovement:
    from decimal import Decimal

    check_role(actor_role, ADMIN_ROLES)

    try:
        movement_type = payload["movement_type"]
        material_id = payload["material_id"]
        source_id = payload.get("source_warehouse_id")
        destination_id = payload.get("destination_warehouse_id")
        quantity = Decimal(str(payload["quantity"]))
        serial_numbers = payload.get("serial_numbers", [])

        if movement_type not in {"issue", "transfer"}:
            raise HTTPException(422, "Movement must be issue or transfer")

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

        if quantity <= 0:
            raise HTTPException(422, "Quantity must be greater than zero")

        warehouse_ids = [source_id]
        if movement_type == "transfer":
            warehouse_ids.append(destination_id)
            if source_id == destination_id:
                raise HTTPException(422, "Source and destination must differ")

        warehouses_result = await db.execute(
            select(Warehouse).where(
                Warehouse.id.in_(warehouse_ids),
                Warehouse.tenant_id == tenant_id,
                Warehouse.is_active.is_(True),
            )
        )
        warehouses = {w.id: w for w in warehouses_result.scalars().all()}
        if any(wid not in warehouses for wid in warehouse_ids):
            raise HTTPException(404, "Active warehouse not found")

        if material.is_serialized:
            if (
                quantity != quantity.to_integral_value()
                or len(serial_numbers) != int(quantity)
                or not serial_numbers
            ):
                raise HTTPException(
                    422,
                    "Serialized material requires one serial number per unit",
                )
        elif serial_numbers:
            raise HTTPException(
                422,
                "Serial numbers are not allowed for non-serialized material",
            )

        balance_result = await db.execute(
            select(StockBalance)
            .where(
                StockBalance.tenant_id == tenant_id,
                StockBalance.material_id == material_id,
                StockBalance.warehouse_id == source_id,
            )
            .with_for_update()
        )
        source_balance = balance_result.scalar_one_or_none()

        if (
            source_balance is None
            or source_balance.quantity_on_hand
            - source_balance.quantity_allocated < quantity
        ):
            raise HTTPException(409, "Insufficient available stock")

        serial_records = []
        if material.is_serialized:
            serial_result = await db.execute(
                select(MaterialSerial)
                .where(
                    MaterialSerial.tenant_id == tenant_id,
                    MaterialSerial.material_id == material_id,
                    MaterialSerial.warehouse_id == source_id,
                    MaterialSerial.serial_number.in_(serial_numbers),
                    MaterialSerial.status == "In Stock",
                )
                .with_for_update()
            )
            serial_records = list(serial_result.scalars().all())

            if len(serial_records) != len(serial_numbers):
                raise HTTPException(
                    409,
                    "One or more serial numbers are not in stock at the source warehouse",
                )

        source_balance.quantity_on_hand -= quantity

        if movement_type == "transfer":
            destination_result = await db.execute(
                select(StockBalance)
                .where(
                    StockBalance.tenant_id == tenant_id,
                    StockBalance.material_id == material_id,
                    StockBalance.warehouse_id == destination_id,
                )
                .with_for_update()
            )
            destination_balance = destination_result.scalar_one_or_none()

            if destination_balance is None:
                destination_balance = StockBalance(
                    tenant_id=tenant_id,
                    material_id=material_id,
                    warehouse_id=destination_id,
                    quantity_on_hand=Decimal("0"),
                    quantity_allocated=Decimal("0"),
                )
                db.add(destination_balance)
                await db.flush()

            destination_balance.quantity_on_hand += quantity

        for serial in serial_records:
            if movement_type == "issue":
                serial.warehouse_id = None
                serial.status = "Issued"
            else:
                serial.warehouse_id = destination_id
                serial.status = "In Stock"

        movement = StockMovement(
            tenant_id=tenant_id,
            material_id=material_id,
            source_warehouse_id=source_id,
            destination_warehouse_id=(
                destination_id if movement_type == "transfer" else None
            ),
            movement_type=movement_type,
            quantity=quantity,
            reference=payload.get("reference"),
            notes=payload.get("notes"),
            performed_by_user_id=performed_by_user_id,
        )
        db.add(movement)
        await db.commit()

        await db.execute(
            text("SELECT set_config('app.current_tenant_id', :tenant_id, true)"),
            {"tenant_id": str(tenant_id)},
        )
        await db.refresh(movement)
        return movement

    except Exception:
        await db.rollback()
        raise


# ---------------------------------------------------------------------------
# Supplier Management
# ---------------------------------------------------------------------------

from app.models.inventory import Supplier


async def list_suppliers(
    db: AsyncSession,
    tenant_id: UUID,
    actor_role: str,
    include_inactive: bool = False,
) -> list[Supplier]:
    check_role(actor_role, WAREHOUSE_VIEW_ROLES)

    query = select(Supplier).where(Supplier.tenant_id == tenant_id)

    if not include_inactive:
        query = query.where(Supplier.is_active.is_(True))

    result = await db.execute(query.order_by(Supplier.name))
    return list(result.scalars().all())


async def get_supplier(
    db: AsyncSession,
    tenant_id: UUID,
    actor_role: str,
    supplier_id: UUID,
) -> Supplier:
    check_role(actor_role, WAREHOUSE_VIEW_ROLES)

    result = await db.execute(
        select(Supplier).where(
            Supplier.id == supplier_id,
            Supplier.tenant_id == tenant_id,
        )
    )
    supplier = result.scalar_one_or_none()

    if supplier is None:
        raise HTTPException(404, "Supplier not found")

    return supplier


async def create_supplier(
    db: AsyncSession,
    tenant_id: UUID,
    actor_role: str,
    payload: dict,
) -> Supplier:
    check_role(actor_role, ADMIN_ROLES)

    name = payload["name"].strip()
    if not name:
        raise HTTPException(422, "Supplier name cannot be blank")

    existing = await db.execute(
        select(Supplier).where(
            Supplier.tenant_id == tenant_id,
            Supplier.name == name,
        )
    )

    if existing.scalar_one_or_none():
        raise HTTPException(409, "Supplier name already exists")

    supplier = Supplier(
        tenant_id=tenant_id,
        **{**payload, "name": name},
    )

    try:
        db.add(supplier)
        await db.commit()
        await db.execute(
            text("SELECT set_config('app.current_tenant_id', :tenant_id, true)"),
            {"tenant_id": str(tenant_id)},
        )
        await db.refresh(supplier)
        return supplier
    except Exception:
        await db.rollback()
        raise


async def update_supplier(
    db: AsyncSession,
    tenant_id: UUID,
    actor_role: str,
    supplier_id: UUID,
    payload: dict,
) -> Supplier:
    check_role(actor_role, ADMIN_ROLES)

    result = await db.execute(
        select(Supplier).where(
            Supplier.id == supplier_id,
            Supplier.tenant_id == tenant_id,
        )
    )
    supplier = result.scalar_one_or_none()

    if supplier is None:
        raise HTTPException(404, "Supplier not found")

    if "name" in payload:
        if payload["name"] is None or not payload["name"].strip():
            raise HTTPException(422, "Supplier name cannot be blank")

        new_name = payload["name"].strip()

        duplicate = await db.execute(
            select(Supplier).where(
                Supplier.tenant_id == tenant_id,
                Supplier.name == new_name,
                Supplier.id != supplier_id,
            )
        )

        if duplicate.scalar_one_or_none():
            raise HTTPException(409, "Supplier name already exists")

        payload["name"] = new_name

    try:
        for field, value in payload.items():
            setattr(supplier, field, value)

        await db.commit()
        await db.execute(
            text("SELECT set_config('app.current_tenant_id', :tenant_id, true)"),
            {"tenant_id": str(tenant_id)},
        )
        await db.refresh(supplier)
        return supplier
    except Exception:
        await db.rollback()
        raise


# ---------------------------------------------------------------------------
# Supplier - Material Associations
# ---------------------------------------------------------------------------

async def list_supplier_items(
    db: AsyncSession,
    tenant_id: UUID,
    actor_role: str,
    supplier_id: UUID,
) -> list[SupplierItem]:
    check_role(actor_role, WAREHOUSE_VIEW_ROLES)

    supplier_result = await db.execute(
        select(Supplier).where(
            Supplier.id == supplier_id,
            Supplier.tenant_id == tenant_id,
        )
    )
    if supplier_result.scalar_one_or_none() is None:
        raise HTTPException(404, "Supplier not found")

    result = await db.execute(
        select(SupplierItem)
        .where(
            SupplierItem.tenant_id == tenant_id,
            SupplierItem.supplier_id == supplier_id,
        )
        .order_by(SupplierItem.material_id)
    )
    return list(result.scalars().all())


async def create_supplier_item(
    db: AsyncSession,
    tenant_id: UUID,
    actor_role: str,
    supplier_id: UUID,
    payload: dict,
) -> SupplierItem:
    check_role(actor_role, ADMIN_ROLES)

    try:
        supplier_result = await db.execute(
            select(Supplier).where(
                Supplier.id == supplier_id,
                Supplier.tenant_id == tenant_id,
                Supplier.is_active.is_(True),
            )
        )
        if supplier_result.scalar_one_or_none() is None:
            raise HTTPException(404, "Active supplier not found")

        material_id = payload["material_id"]
        material_result = await db.execute(
            select(Material).where(
                Material.id == material_id,
                Material.tenant_id == tenant_id,
                Material.is_active.is_(True),
            )
        )
        if material_result.scalar_one_or_none() is None:
            raise HTTPException(404, "Active material not found")

        existing = await db.execute(
            select(SupplierItem).where(
                SupplierItem.tenant_id == tenant_id,
                SupplierItem.supplier_id == supplier_id,
                SupplierItem.material_id == material_id,
            )
        )
        if existing.scalar_one_or_none():
            raise HTTPException(
                409, "Material is already associated with this supplier"
            )

        item = SupplierItem(
            tenant_id=tenant_id,
            supplier_id=supplier_id,
            **payload,
        )
        db.add(item)
        await db.commit()

        await db.execute(
            text("SELECT set_config('app.current_tenant_id', :tenant_id, true)"),
            {"tenant_id": str(tenant_id)},
        )
        await db.refresh(item)
        return item

    except Exception:
        await db.rollback()
        raise


async def update_supplier_item(
    db: AsyncSession,
    tenant_id: UUID,
    actor_role: str,
    supplier_id: UUID,
    supplier_item_id: UUID,
    payload: dict,
) -> SupplierItem:
    check_role(actor_role, ADMIN_ROLES)

    item_result = await db.execute(
        select(SupplierItem).where(
            SupplierItem.id == supplier_item_id,
            SupplierItem.supplier_id == supplier_id,
            SupplierItem.tenant_id == tenant_id,
        )
    )
    item = item_result.scalar_one_or_none()

    if item is None:
        raise HTTPException(404, "Supplier material association not found")

    try:
        for field, value in payload.items():
            setattr(item, field, value)

        await db.commit()

        await db.execute(
            text("SELECT set_config('app.current_tenant_id', :tenant_id, true)"),
            {"tenant_id": str(tenant_id)},
        )
        await db.refresh(item)
        return item

    except Exception:
        await db.rollback()
        raise

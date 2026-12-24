import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Index,
    Boolean,
    Date,
    ForeignKey,
    ForeignKeyConstraint,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import TenantScopedModel


class Warehouse(TenantScopedModel):
    __tablename__ = "warehouses"
    __table_args__ = (
        UniqueConstraint("tenant_id", "name"),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("tenants.id"),
        nullable=False, index=True,
    )
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    address: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_default: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True
    )


class Material(TenantScopedModel):
    __tablename__ = "materials"
    __table_args__ = (
        UniqueConstraint("tenant_id", "sku"),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("tenants.id"),
        nullable=False, index=True,
    )
    sku: Mapped[str] = mapped_column(String(100), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(String(100), nullable=False)
    make: Mapped[str | None] = mapped_column(String(150), nullable=True)
    model: Mapped[str | None] = mapped_column(String(150), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    unit_of_measure: Mapped[str] = mapped_column(
        String(30), nullable=False
    )
    is_serialized: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    warranty_months: Mapped[int | None] = mapped_column(
        nullable=True
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True
    )



class Supplier(TenantScopedModel):
    __tablename__ = "suppliers"
    __table_args__ = (UniqueConstraint("tenant_id", "name"),)

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("tenants.id"),
        nullable=False, index=True,
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    contact_person: Mapped[str | None] = mapped_column(
        String(150), nullable=True
    )
    email: Mapped[str | None] = mapped_column(String(254), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(30), nullable=True)
    address: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True
    )


class SupplierItem(TenantScopedModel):
    __tablename__ = "supplier_items"
    __table_args__ = (
        UniqueConstraint(
            "tenant_id", "supplier_id", "material_id",
            name="uq_supplier_items_supplier_material",
        ),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("tenants.id"),
        nullable=False, index=True,
    )
    supplier_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("suppliers.id"),
        nullable=False, index=True,
    )
    material_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("materials.id"),
        nullable=False, index=True,
    )
    supplier_sku: Mapped[str | None] = mapped_column(
        "supplier_item_code", String(150), nullable=True
    )
    unit_cost: Mapped[Decimal | None] = mapped_column(
        "unit_price", Numeric(14, 2), nullable=True
    )
    currency: Mapped[str] = mapped_column(
        String(3), nullable=False
    )
    lead_time_days: Mapped[int | None] = mapped_column(
        nullable=True
    )
    is_preferred: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )

class StockBalance(TenantScopedModel):
    __tablename__ = "stock_balances"
    __table_args__ = (
        UniqueConstraint("tenant_id", "material_id", "warehouse_id"),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("tenants.id"),
        nullable=False, index=True,
    )
    material_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("materials.id"),
        nullable=False, index=True,
    )
    warehouse_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("warehouses.id"),
        nullable=False, index=True,
    )
    quantity_on_hand: Mapped[Decimal] = mapped_column(
        Numeric(14, 3), nullable=False, default=Decimal("0")
    )
    quantity_allocated: Mapped[Decimal] = mapped_column(
        Numeric(14, 3), nullable=False, default=Decimal("0")
    )


class MaterialSerial(TenantScopedModel):
    __tablename__ = "material_serials"
    __table_args__ = (
        UniqueConstraint("tenant_id", "serial_number"),
        UniqueConstraint(
            "tenant_id", "id",
            name="uq_material_serials_tenant_id_id",
        ),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("tenants.id"),
        nullable=False, index=True,
    )
    material_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("materials.id"),
        nullable=False, index=True,
    )
    warehouse_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("warehouses.id"),
        nullable=True, index=True,
    )
    serial_number: Mapped[str] = mapped_column(
        String(200), nullable=False
    )
    warranty_start_date: Mapped[date | None] = mapped_column(
        Date, nullable=True
    )
    warranty_end_date: Mapped[date | None] = mapped_column(
        Date, nullable=True
    )
    status: Mapped[str] = mapped_column(
        String(50), nullable=False, default="In Stock"
    )


class StockMovement(TenantScopedModel):
    __tablename__ = "stock_movements"

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("tenants.id"),
        nullable=False, index=True,
    )
    material_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("materials.id"),
        nullable=False, index=True,
    )
    source_warehouse_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("warehouses.id"),
        nullable=True,
    )
    destination_warehouse_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("warehouses.id"),
        nullable=True,
    )
    serial_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("material_serials.id"),
        nullable=True,
    )
    movement_type: Mapped[str] = mapped_column(
        String(50), nullable=False
    )
    quantity: Mapped[Decimal] = mapped_column(
        Numeric(14, 3), nullable=False
    )
    reference: Mapped[str | None] = mapped_column(
        String(150), nullable=True
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    performed_by_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id"),
        nullable=False,
    )


class ProjectStockAllocation(TenantScopedModel):
    __tablename__ = "project_stock_allocations"
    __table_args__ = (
        UniqueConstraint(
            "tenant_id", "id",
            name="uq_project_stock_allocations_tenant_id_id",
        ),
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("tenants.id"),
        nullable=False, index=True,
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("projects.id"),
        nullable=False, index=True,
    )
    material_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("materials.id"),
        nullable=False, index=True,
    )
    warehouse_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("warehouses.id"),
        nullable=False, index=True,
    )
    quantity_allocated: Mapped[Decimal] = mapped_column(
        Numeric(14, 3), nullable=False,
    )
    quantity_issued: Mapped[Decimal] = mapped_column(
        Numeric(14, 3), nullable=False, default=Decimal("0"),
    )
    quantity_released: Mapped[Decimal] = mapped_column(
        Numeric(14, 3), nullable=False, default=Decimal("0"),
    )
    status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="Active",
    )
    performed_by_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id"),
        nullable=False,
    )


class ProjectStockAllocationSerial(TenantScopedModel):
    __tablename__ = "project_stock_allocation_serials"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "allocation_id"],
            ["project_stock_allocations.tenant_id",
             "project_stock_allocations.id"],
            name="fk_allocation_serials_tenant_allocation",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "material_serial_id"],
            ["material_serials.tenant_id", "material_serials.id"],
            name="fk_allocation_serials_tenant_material_serial",
        ),
        CheckConstraint(
            "status IN ('Allocated', 'Issued', 'Released')",
            name="ck_project_stock_allocation_serials_status",
        ),
        Index(
            "uq_active_project_stock_allocation_serial",
            "material_serial_id",
            unique=True,
            postgresql_where=text("status = 'Allocated'"),
        ),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("tenants.id"),
        nullable=False, index=True,
    )
    allocation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), nullable=False, index=True,
    )
    material_serial_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), nullable=False, index=True,
    )
    status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="Allocated",
    )

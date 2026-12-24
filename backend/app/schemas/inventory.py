from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class WarehouseCreate(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    address: str | None = None
    is_default: bool = False


class WarehouseResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    address: str | None
    is_default: bool
    is_active: bool
    created_at: datetime


class MaterialCreate(BaseModel):
    sku: str = Field(min_length=1, max_length=100)
    name: str = Field(min_length=1, max_length=200)
    category: str = Field(min_length=1, max_length=100)
    make: str | None = None
    model: str | None = None
    description: str | None = None
    unit_of_measure: str = Field(min_length=1, max_length=30)
    is_serialized: bool = False
    warranty_months: int | None = Field(default=None, ge=0)


class MaterialResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    sku: str
    name: str
    category: str
    make: str | None
    model: str | None
    description: str | None
    unit_of_measure: str
    is_serialized: bool
    warranty_months: int | None
    is_active: bool
    created_at: datetime


class StockBalanceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    material_id: UUID
    warehouse_id: UUID
    quantity_on_hand: Decimal
    quantity_allocated: Decimal


class StockMovementCreate(BaseModel):
    material_id: UUID
    movement_type: str
    quantity: Decimal = Field(gt=0)
    source_warehouse_id: UUID | None = None
    destination_warehouse_id: UUID | None = None
    serial_id: UUID | None = None
    serial_numbers: list[str] = Field(default_factory=list)
    reference: str | None = Field(default=None, max_length=150)
    notes: str | None = None

    @model_validator(mode="after")
    def validate_warehouses(self):
        if self.movement_type == "receipt":
            if not self.destination_warehouse_id:
                raise ValueError("Receipt requires a destination warehouse")

            self.serial_numbers = [
                number.strip() for number in self.serial_numbers
            ]
            if any(not number for number in self.serial_numbers):
                raise ValueError("Serial numbers cannot be blank")
            if len(set(self.serial_numbers)) != len(self.serial_numbers):
                raise ValueError("Duplicate serial numbers are not allowed")
            if self.serial_numbers and (
                self.quantity != self.quantity.to_integral_value()
                or len(self.serial_numbers) != int(self.quantity)
            ):
                raise ValueError(
                    "For serialised materials, quantity must equal "
                    "the number of serial numbers"
                )
        elif self.movement_type in {"issue", "transfer"}:
            self.serial_numbers = [
                number.strip() for number in self.serial_numbers
            ]
            if any(not number for number in self.serial_numbers):
                raise ValueError("Serial numbers cannot be blank")
            if len(set(self.serial_numbers)) != len(self.serial_numbers):
                raise ValueError("Duplicate serial numbers are not allowed")
            if self.serial_numbers and (
                self.quantity != self.quantity.to_integral_value()
                or len(self.serial_numbers) != int(self.quantity)
            ):
                raise ValueError(
                    "For serialised materials, quantity must equal "
                    "the number of serial numbers"
                )
        elif self.serial_numbers:
            raise ValueError(
                "Serial numbers are only accepted for receipt, issue or transfer"
            )

        if self.movement_type == "issue" and not self.source_warehouse_id:
            raise ValueError("Issue requires a source warehouse")

        if self.movement_type == "transfer":
            if not self.source_warehouse_id or not self.destination_warehouse_id:
                raise ValueError("Transfer requires source and destination warehouses")
            if self.source_warehouse_id == self.destination_warehouse_id:
                raise ValueError("Source and destination warehouses must differ")

        if self.movement_type not in {"receipt", "issue", "transfer"}:
            raise ValueError("Unsupported movement type")

        return self


class StockMovementResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    material_id: UUID
    source_warehouse_id: UUID | None
    destination_warehouse_id: UUID | None
    serial_id: UUID | None
    movement_type: str
    quantity: Decimal
    reference: str | None
    notes: str | None
    performed_by_user_id: UUID
    created_at: datetime


class MaterialSerialResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    material_id: UUID
    warehouse_id: UUID | None
    serial_number: str
    warranty_start_date: date | None
    warranty_end_date: date | None
    status: str


from datetime import date
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class TaxRateCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    percentage: Decimal = Field(ge=0, le=100)


class TaxRateUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    percentage: Decimal | None = Field(default=None, ge=0, le=100)
    is_active: bool | None = None


class TaxRateResponse(BaseModel):
    id: UUID
    name: str
    percentage: Decimal
    is_active: bool


class ProposalLineItemInput(BaseModel):
    description: str = Field(min_length=1)
    make_model: str | None = Field(default=None, max_length=255)
    quantity: Decimal = Field(gt=0, max_digits=14, decimal_places=3)
    unit: str = Field(min_length=1, max_length=50)
    unit_price: Decimal = Field(ge=0, max_digits=14, decimal_places=2)
    discount_percentage: Decimal = Field(
        default=Decimal("0.00"),
        ge=0,
        le=100,
        max_digits=5,
        decimal_places=2,
    )
    tax_rate_id: UUID


class ProposalCreate(BaseModel):
    customer_id: UUID
    site_id: UUID
    lead_id: UUID | None = None
    line_items: list[ProposalLineItemInput] = Field(default_factory=list)


class ProposalDraftUpdate(BaseModel):
    line_items: list[ProposalLineItemInput]


class ProposalLineItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    description: str
    make_model: str | None
    quantity: Decimal
    unit: str
    unit_price: Decimal
    discount_percentage: Decimal
    tax_rate_id: UUID
    tax_rate_name: str
    tax_percentage: Decimal
    gross_amount: Decimal
    discount_amount: Decimal
    taxable_amount: Decimal
    tax_amount: Decimal
    line_total: Decimal


class ProposalResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    customer_id: UUID
    site_id: UUID
    lead_id: UUID | None
    previous_version_id: UUID | None
    version: int
    status: str
    currency: str
    issue_date: date | None
    validity_date: date | None
    subtotal: Decimal
    discount_total: Decimal
    tax_total: Decimal
    grand_total: Decimal
    is_locked: bool
    line_items: list[ProposalLineItemResponse] = Field(default_factory=list)
    customer_comments: str | None = None




class ProposalIssueRequest(BaseModel):
    validity_date: date


class ProposalDecisionRequest(BaseModel):
    decision: str = Field(pattern="^(accepted|rejected)$")
    customer_comments: str | None = None

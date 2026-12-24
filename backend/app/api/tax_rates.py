from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import require_role
from app.models.tenant import Tenant
from app.schemas.proposal import TaxRateCreate, TaxRateResponse, TaxRateUpdate

router = APIRouter(
    prefix="/api/v1/proposal-tax-rates",
    tags=["Proposal Tax Rates"],
)

tenant_admin_dependency = Depends(require_role("tenant_admin"))
db_dependency = Depends(get_db)


def _get_rates(tenant: Tenant) -> list[dict]:
    settings = tenant.settings or {}
    proposal_settings = settings.get("proposal", {})
    return proposal_settings.get("tax_rates", [])


def _response(rate: dict) -> dict:
    return {
        "id": rate["id"],
        "name": rate["name"],
        "percentage": rate["percentage"],
        "is_active": rate["is_active"],
    }


async def _lock_tenant(
    db: AsyncSession,
    tenant_id: UUID,
) -> Tenant:
    result = await db.execute(
        select(Tenant)
        .where(Tenant.id == tenant_id)
        .with_for_update()
    )
    tenant = result.scalar_one_or_none()

    if tenant is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tenant not found",
        )

    return tenant


@router.get("/", response_model=list[TaxRateResponse])
async def list_tax_rates(
    current_user: dict = tenant_admin_dependency,
    db: AsyncSession = db_dependency,
):
    tenant = await _lock_tenant(
        db,
        UUID(current_user["tenant_id"]),
    )
    return [_response(rate) for rate in _get_rates(tenant)]


@router.post(
    "/",
    response_model=TaxRateResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_tax_rate(
    payload: TaxRateCreate,
    current_user: dict = tenant_admin_dependency,
    db: AsyncSession = db_dependency,
):
    tenant = await _lock_tenant(
        db,
        UUID(current_user["tenant_id"]),
    )

    settings = dict(tenant.settings or {})
    proposal_settings = dict(settings.get("proposal", {}))
    rates = list(proposal_settings.get("tax_rates", []))

    rate = {
        "id": str(uuid4()),
        "name": payload.name.strip(),
        "percentage": float(payload.percentage),
        "is_active": True,
    }

    rates.append(rate)
    proposal_settings["tax_rates"] = rates
    settings["proposal"] = proposal_settings
    tenant.settings = settings

    await db.commit()

    return _response(rate)


@router.patch(
    "/{rate_id}",
    response_model=TaxRateResponse,
)
async def update_tax_rate(
    rate_id: UUID,
    payload: TaxRateUpdate,
    current_user: dict = tenant_admin_dependency,
    db: AsyncSession = db_dependency,
):
    tenant = await _lock_tenant(
        db,
        UUID(current_user["tenant_id"]),
    )

    settings = dict(tenant.settings or {})
    proposal_settings = dict(settings.get("proposal", {}))
    rates = list(proposal_settings.get("tax_rates", []))

    rate = next(
        (item for item in rates if item["id"] == str(rate_id)),
        None,
    )

    if rate is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tax rate not found",
        )

    updates = payload.model_dump(exclude_unset=True)

    if "name" in updates and updates["name"] is not None:
        rate["name"] = updates["name"].strip()

    if "percentage" in updates and updates["percentage"] is not None:
        rate["percentage"] = float(updates["percentage"])

    if "is_active" in updates and updates["is_active"] is not None:
        rate["is_active"] = updates["is_active"]

    proposal_settings["tax_rates"] = rates
    settings["proposal"] = proposal_settings
    tenant.settings = settings

    await db.commit()

    return _response(rate)

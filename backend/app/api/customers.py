from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import require_role
from app.models.customer import Customer
from app.models.site import Site
from app.schemas.customer import (
    CustomerDetailResponse,
    CustomerListResponse,
    CustomerResponse,
    SiteCreate,
    SiteResponse,
)

router = APIRouter(prefix="/api/v1/customers", tags=["Customer Management"])

read_dependency = Depends(require_role("tenant_admin", "sales", "read_only"))
write_dependency = Depends(require_role("tenant_admin", "sales"))
db_dependency = Depends(get_db)


@router.get("/", response_model=list[CustomerListResponse])
async def list_customers(
    current_user: dict[str, Any] = read_dependency,
    db: AsyncSession = db_dependency,
):
    tenant_id = UUID(current_user["tenant_id"])

    query = (
        select(
            Customer,
            func.count(Site.id).label("site_count"),
        )
        .outerjoin(Site, Site.customer_id == Customer.id)
        .where(Customer.tenant_id == tenant_id)
        .group_by(Customer.id)
        .order_by(Customer.created_at.desc())
    )

    result = await db.execute(query)

    return [
        CustomerListResponse(
            **CustomerResponse.model_validate(customer).model_dump(),
            site_count=site_count,
        )
        for customer, site_count in result.all()
    ]


@router.get("/{customer_id}", response_model=CustomerDetailResponse)
async def get_customer(
    customer_id: UUID,
    current_user: dict[str, Any] = read_dependency,
    db: AsyncSession = db_dependency,
):
    tenant_id = UUID(current_user["tenant_id"])

    result = await db.execute(
        select(Customer).where(
            Customer.id == customer_id,
            Customer.tenant_id == tenant_id,
        )
    )
    customer = result.scalar_one_or_none()

    if customer is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Customer not found",
        )

    sites_result = await db.execute(
        select(Site)
        .where(
            Site.customer_id == customer_id,
            Site.tenant_id == tenant_id,
        )
        .order_by(Site.created_at)
    )

    return CustomerDetailResponse(
        **CustomerResponse.model_validate(customer).model_dump(),
        sites=[
            SiteResponse.model_validate(site)
            for site in sites_result.scalars().all()
        ],
    )


@router.post(
    "/{customer_id}/sites",
    response_model=SiteResponse,
    status_code=status.HTTP_201_CREATED,
)
async def add_customer_site(
    customer_id: UUID,
    payload: SiteCreate,
    current_user: dict[str, Any] = write_dependency,
    db: AsyncSession = db_dependency,
):
    tenant_id = UUID(current_user["tenant_id"])

    result = await db.execute(
        select(Customer).where(
            Customer.id == customer_id,
            Customer.tenant_id == tenant_id,
        )
    )
    customer = result.scalar_one_or_none()

    if customer is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Customer not found",
        )

    site = Site(
        tenant_id=tenant_id,
        customer_id=customer_id,
        address=payload.address,
        latitude=payload.latitude,
        longitude=payload.longitude,
        attributes={},
    )

    db.add(site)
    await db.flush()
    await db.refresh(site)
    await db.commit()

    return SiteResponse.model_validate(site)

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.core.database import AdminSessionLocal
from app.core.security import require_role
from app.models.tenant import Tenant
from app.schemas.tenant import TenantCreate, TenantUpdate

router = APIRouter(
    prefix="/api/v1/admin/tenants",
    tags=["Platform Admin - Tenants"],
)

platform_admin = Depends(require_role("platform_admin"))


@router.post("/", status_code=status.HTTP_201_CREATED)
async def create_tenant(
    payload: TenantCreate,
    current_user: dict = platform_admin,
):
    async with AdminSessionLocal() as session:
        tenant = Tenant(
            name=payload.name,
            slug=payload.slug,
            status=payload.status,
            plan=payload.plan,
            settings=payload.settings,
        )
        session.add(tenant)

        try:
            await session.commit()
        except IntegrityError as exc:
            await session.rollback()
            raise HTTPException(
                status_code=409,
                detail="Tenant slug already exists",
            ) from exc

        await session.refresh(tenant)

        return {
            "id": str(tenant.id),
            "name": tenant.name,
            "slug": tenant.slug,
            "status": tenant.status,
            "plan": tenant.plan,
            "logo_s3_key": tenant.logo_s3_key,
            "settings": tenant.settings,
        }


@router.get("/")
async def list_tenants(
    current_user: dict = platform_admin,
):
    async with AdminSessionLocal() as session:
        result = await session.execute(
            select(Tenant).order_by(Tenant.name)
        )
        tenants = result.scalars().all()

        return [
            {
                "id": str(tenant.id),
                "name": tenant.name,
                "slug": tenant.slug,
                "status": tenant.status,
                "plan": tenant.plan,
                "logo_s3_key": tenant.logo_s3_key,
                "settings": tenant.settings,
            }
            for tenant in tenants
        ]


@router.get("/{tenant_id}")
async def get_tenant(
    tenant_id: UUID,
    current_user: dict = platform_admin,
):
    async with AdminSessionLocal() as session:
        tenant = await session.get(Tenant, tenant_id)

        if tenant is None:
            raise HTTPException(status_code=404, detail="Tenant not found")

        return {
            "id": str(tenant.id),
            "name": tenant.name,
            "slug": tenant.slug,
            "status": tenant.status,
            "plan": tenant.plan,
            "logo_s3_key": tenant.logo_s3_key,
            "settings": tenant.settings,
        }


@router.patch("/{tenant_id}")
async def update_tenant(
    tenant_id: UUID,
    payload: TenantUpdate,
    current_user: dict = platform_admin,
):
    async with AdminSessionLocal() as session:
        tenant = await session.get(Tenant, tenant_id)

        if tenant is None:
            raise HTTPException(status_code=404, detail="Tenant not found")

        for field, value in payload.model_dump(exclude_unset=True).items():
            setattr(tenant, field, value)

        try:
            await session.commit()
        except IntegrityError as exc:
            await session.rollback()
            raise HTTPException(
                status_code=409,
                detail="Tenant update conflicts with existing data",
            ) from exc

        await session.refresh(tenant)

        return {
            "id": str(tenant.id),
            "name": tenant.name,
            "slug": tenant.slug,
            "status": tenant.status,
            "plan": tenant.plan,
            "logo_s3_key": tenant.logo_s3_key,
            "settings": tenant.settings,
        }

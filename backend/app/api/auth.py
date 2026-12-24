
from typing import Any

from fastapi import APIRouter, Depends

from app.core.security import get_current_tenant, get_current_user

router = APIRouter(prefix="/api/auth", tags=["Authentication"])

current_user_dependency = Depends(get_current_user)
current_tenant_dependency = Depends(get_current_tenant)


@router.get("/me")
async def get_me(
    current_user: dict[str, Any] = current_user_dependency,
    current_tenant: dict[str, Any] = current_tenant_dependency,
) -> dict[str, Any]:
    return {
        "user": current_user,
        "tenant": current_tenant,
    }


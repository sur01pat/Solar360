import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.security import require_role
from app.models.user import User
from app.modules.auth.invitation_service import (
    delete_created_cognito_user,
    invite_cognito_user,
)
from app.schemas.user import UserInvite, UserResponse, UserRoleUpdate

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/v1/users",
    tags=["Tenant User Administration"],
)

tenant_admin_dependency = Depends(require_role("tenant_admin"))
db_dependency = Depends(get_db)


async def _cleanup_new_cognito_user(
    email: str,
    tenant_id: UUID,
) -> None:
    try:
        await delete_created_cognito_user(email)
    except Exception:
        logger.exception(
            "Failed to clean up Cognito account after database failure "
            "for tenant_id=%s",
            tenant_id,
        )


@router.get("/", response_model=list[UserResponse])
async def list_users(
    current_user: dict = tenant_admin_dependency,
    db: AsyncSession = db_dependency,
):
    tenant_id = UUID(current_user["tenant_id"])

    result = await db.execute(
        select(User)
        .where(User.tenant_id == tenant_id)
        .order_by(User.created_at.desc())
    )

    return [
        {
            "id": str(user.id),
            "email": user.email,
            "role": user.role,
            "is_active": user.is_active,
        }
        for user in result.scalars().all()
    ]


@router.post(
    "/",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
)
async def invite_user(
    payload: UserInvite,
    current_user: dict = tenant_admin_dependency,
    db: AsyncSession = db_dependency,
):
    tenant_id = UUID(current_user["tenant_id"])
    email = str(payload.email).strip().lower()

    result = await db.execute(
        select(User).where(
            User.tenant_id == tenant_id,
            func.lower(User.email) == email,
        )
    )

    if result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this email already exists in this tenant",
        )

    try:
        invitation = await invite_cognito_user(
            email=email,
            tenant_id=tenant_id,
            role=payload.role,
            login_url=settings.frontend_base_url,
        )
    except RuntimeError as exc:
        logger.exception(
            "User invitation failed for tenant_id=%s",
            tenant_id,
        )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unable to create the user invitation",
        ) from exc
    except Exception as exc:
        logger.exception(
            "Unexpected invitation failure for tenant_id=%s",
            tenant_id,
        )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unable to create the user invitation",
        ) from exc

    user = User(
        tenant_id=tenant_id,
        cognito_sub=invitation["cognito_sub"],
        email=email,
        role=payload.role,
        is_active=True,
    )

    try:
        db.add(user)
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()

        if invitation.get("cognito_created", False):
            await _cleanup_new_cognito_user(email, tenant_id)

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="User already exists",
        ) from exc
    except Exception as exc:
        await db.rollback()

        if invitation.get("cognito_created", False):
            await _cleanup_new_cognito_user(email, tenant_id)

        logger.exception(
            "Database failure while saving invited user "
            "for tenant_id=%s",
            tenant_id,
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to save the invited user",
        ) from exc

    return {
        "id": str(user.id),
        "email": user.email,
        "role": user.role,
        "is_active": user.is_active,
    }


@router.patch("/{user_id}/role", response_model=UserResponse)
async def update_user_role(
    user_id: UUID,
    payload: UserRoleUpdate,
    current_user: dict = tenant_admin_dependency,
    db: AsyncSession = db_dependency,
):
    result = await db.execute(
        select(User).where(
            User.id == user_id,
            User.tenant_id == UUID(current_user["tenant_id"]),
        )
    )

    user = result.scalar_one_or_none()

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    user.role = payload.role

    await db.commit()

    return {
        "id": str(user.id),
        "email": user.email,
        "role": user.role,
        "is_active": user.is_active,
    }


@router.patch("/{user_id}/status", response_model=UserResponse)
async def update_user_status(
    user_id: UUID,
    is_active: bool,
    current_user: dict = tenant_admin_dependency,
    db: AsyncSession = db_dependency,
):
    result = await db.execute(
        select(User).where(
            User.id == user_id,
            User.tenant_id == UUID(current_user["tenant_id"]),
        )
    )

    user = result.scalar_one_or_none()

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    user.is_active = is_active

    await db.commit()

    return {
        "id": str(user.id),
        "email": user.email,
        "role": user.role,
        "is_active": user.is_active,
    }

import asyncio
import time
from typing import Any
from uuid import UUID

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWKClient
from sqlalchemy import select, text

from app.core.config import settings
from app.core.database import AppSessionLocal
from app.models.tenant import Tenant
from app.models.user import User

bearer_scheme = HTTPBearer(auto_error=False)
bearer_dependency = Depends(bearer_scheme)

JWKS_CACHE_TTL = 3600

_jwks_client: PyJWKClient | None = None
_jwks_created_at = 0.0
_jwks_lock = asyncio.Lock()


async def get_jwks_client() -> PyJWKClient:
    global _jwks_client, _jwks_created_at

    async with _jwks_lock:
        if (
            _jwks_client is None
            or time.monotonic() - _jwks_created_at >= JWKS_CACHE_TTL
        ):
            _jwks_client = PyJWKClient(
                settings.cognito_jwks_url,
                cache_keys=True,
                lifespan=JWKS_CACHE_TTL,
            )
            _jwks_created_at = time.monotonic()

        return _jwks_client


async def verify_cognito_token(token: str) -> dict[str, Any]:
    try:
        client = await get_jwks_client()

        signing_key = await asyncio.to_thread(
            client.get_signing_key_from_jwt,
            token,
        )

        claims = jwt.decode(
            token,
            signing_key.key,
            algorithms=["RS256"],
            issuer=settings.cognito_issuer,
            audience=settings.cognito_client_id,
            options={
                "require": ["exp", "iat", "sub", "iss", "aud"],
            },
        )

        if claims.get("token_use") != "id":
            raise jwt.InvalidTokenError("Expected Cognito ID token")

        tenant_id = claims.get("custom:tenant_id")

        if not tenant_id:
            raise jwt.InvalidTokenError("Tenant claim is missing")

        UUID(str(tenant_id))

        return claims

    except (
        jwt.PyJWKClientError,
        jwt.PyJWTError,
        ValueError,
        TypeError,
        KeyError,
    ) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


async def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = bearer_dependency,
) -> dict[str, Any]:
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )

    claims = await verify_cognito_token(credentials.credentials)
    tenant_uuid = UUID(str(claims["custom:tenant_id"]))

    async with AppSessionLocal() as session:
        await session.execute(
            text(
                "SELECT set_config("
                "'app.current_tenant_id', :tenant_id, true)"
            ),
            {"tenant_id": str(tenant_uuid)},
        )

        result = await session.execute(
            select(User).where(
                User.cognito_sub == claims["sub"],
                User.tenant_id == tenant_uuid,
            )
        )
        user = result.scalar_one_or_none()

        tenant_result = await session.execute(
            select(Tenant.status).where(Tenant.id == tenant_uuid)
        )
        tenant_status = tenant_result.scalar_one_or_none()

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is not provisioned",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is deactivated",
        )

    if tenant_status != "active":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tenant is unavailable",
        )

    request.state.tenant_id = str(user.tenant_id)

    return {
        "id": user.cognito_sub,
        "db_user_id": str(user.id),
        "email": user.email,
        "tenant_id": str(user.tenant_id),
        "role": user.role,
    }


current_user_dependency = Depends(get_current_user)


async def get_current_tenant(
    current_user: dict[str, Any] = current_user_dependency,
) -> dict[str, Any]:
    tenant_uuid = UUID(current_user["tenant_id"])

    async with AppSessionLocal() as session:
        await session.execute(
            text(
                "SELECT set_config("
                "'app.current_tenant_id', :tenant_id, true)"
            ),
            {"tenant_id": str(tenant_uuid)},
        )

        result = await session.execute(
            select(Tenant).where(Tenant.id == tenant_uuid)
        )
        tenant = result.scalar_one_or_none()

    if tenant is None or tenant.status != "active":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tenant is unavailable",
        )

    return {
        "id": str(tenant.id),
        "name": tenant.name,
        "slug": tenant.slug,
        "status": tenant.status,
        "plan": tenant.plan,
        "logo_s3_key": tenant.logo_s3_key,
        "settings": tenant.settings,
    }


def require_role(*roles: str):
    async def role_checker(
        current_user: dict[str, Any] = current_user_dependency,
    ) -> dict[str, Any]:
        if current_user["role"] not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to access this resource",
            )

        return current_user

    return role_checker

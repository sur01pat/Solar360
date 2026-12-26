from collections.abc import AsyncGenerator
from uuid import UUID

from fastapi import Request
from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import settings

admin_engine = create_async_engine(
    settings.database_url_admin,
    pool_pre_ping=True,
)

app_engine = create_async_engine(
    settings.database_url_app,
    pool_pre_ping=True,
)

registration_engine = create_async_engine(
    settings.database_url_registration,
    pool_pre_ping=True,
)

AdminSessionLocal = async_sessionmaker(
    bind=admin_engine,
    class_=AsyncSession,
    expire_on_commit=False,
)

AppSessionLocal = async_sessionmaker(
    bind=app_engine,
    class_=AsyncSession,
    expire_on_commit=False,
)

RegistrationSessionLocal = async_sessionmaker(
    bind=registration_engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def get_db(request: Request) -> AsyncGenerator[AsyncSession, None]:
    tenant_id = getattr(request.state, "tenant_id", None)

    if not tenant_id:
        raise RuntimeError("Tenant context is required")

    try:
        tenant_uuid = UUID(str(tenant_id))
    except ValueError as exc:
        raise RuntimeError("Invalid tenant context") from exc

    async with AppSessionLocal() as session:
        await session.execute(
            text(
                "SELECT set_config("
                "'app.current_tenant_id', :tenant_id, true)"
            ),
            {"tenant_id": str(tenant_uuid)},
        )

        yield session

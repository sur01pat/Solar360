import asyncio
from uuid import uuid4

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.api import admin_tenants
from app.core.config import settings
from app.main import app
from app.models.tenant import Tenant


@pytest.fixture
def database_sessions(monkeypatch):
    engine = create_async_engine(
        settings.database_url_admin,
        poolclass=NullPool,
    )
    session_factory = async_sessionmaker(engine)

    monkeypatch.setattr(
        admin_tenants,
        "AdminSessionLocal",
        session_factory,
    )

    yield session_factory

    asyncio.run(engine.dispose())


@pytest.fixture
def client(database_sessions):
    original_overrides = app.dependency_overrides.copy()

    async def allow_platform_admin():
        return {
            "id": "test-platform-admin",
            "email": "admin@example.com",
            "role": "platform_admin",
        }

    app.dependency_overrides[
        admin_tenants.platform_admin.dependency
    ] = allow_platform_admin

    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(original_overrides)


@pytest.fixture
def tenant_slug():
    return f"test-tenant-{uuid4().hex[:12]}"


@pytest.fixture
def cleanup_tenant(database_sessions):
    slugs = []
    yield slugs

    async def remove_tenants():
        async with database_sessions() as session:
            await session.execute(
                delete(Tenant).where(Tenant.slug.in_(slugs))
            )
            await session.commit()

    asyncio.run(remove_tenants())


def test_create_and_get_tenant(client, tenant_slug, cleanup_tenant):
    cleanup_tenant.append(tenant_slug)

    response = client.post(
        "/api/v1/admin/tenants/",
        json={
            "name": "Solar360 API Test",
            "slug": tenant_slug,
            "status": "active",
            "plan": "starter",
            "settings": {},
        },
    )

    assert response.status_code == 201
    created = response.json()
    assert created["slug"] == tenant_slug

    get_response = client.get(
        f"/api/v1/admin/tenants/{created['id']}"
    )

    assert get_response.status_code == 200
    assert get_response.json()["id"] == created["id"]


def test_duplicate_tenant_slug_returns_conflict(
    client,
    tenant_slug,
    cleanup_tenant,
):
    cleanup_tenant.append(tenant_slug)

    payload = {
        "name": "Solar360 Duplicate Test",
        "slug": tenant_slug,
        "status": "active",
        "plan": "starter",
        "settings": {},
    }

    first = client.post("/api/v1/admin/tenants/", json=payload)
    second = client.post("/api/v1/admin/tenants/", json=payload)

    assert first.status_code == 201
    assert second.status_code == 409


def test_list_tenants(client, tenant_slug, cleanup_tenant):
    cleanup_tenant.append(tenant_slug)

    response = client.post(
        "/api/v1/admin/tenants/",
        json={
            "name": "Solar360 List Test",
            "slug": tenant_slug,
            "status": "active",
            "plan": "starter",
            "settings": {},
        },
    )

    assert response.status_code == 201

    list_response = client.get("/api/v1/admin/tenants/")

    assert list_response.status_code == 200
    assert any(
        tenant["slug"] == tenant_slug
        for tenant in list_response.json()
    )


def test_suspend_tenant(client, tenant_slug, cleanup_tenant):
    cleanup_tenant.append(tenant_slug)

    create_response = client.post(
        "/api/v1/admin/tenants/",
        json={
            "name": "Solar360 Suspend Test",
            "slug": tenant_slug,
            "status": "active",
            "plan": "starter",
            "settings": {},
        },
    )

    assert create_response.status_code == 201
    tenant_id = create_response.json()["id"]

    update_response = client.patch(
        f"/api/v1/admin/tenants/{tenant_id}",
        json={"status": "suspended"},
    )

    assert update_response.status_code == 200
    assert update_response.json()["status"] == "suspended"


def test_missing_tenant_returns_404(client):
    response = client.get(
        f"/api/v1/admin/tenants/{uuid4()}"
    )

    assert response.status_code == 404


def test_non_platform_admin_is_forbidden():
    original_overrides = app.dependency_overrides.copy()

    async def deny_platform_admin():
        raise HTTPException(
            status_code=403,
            detail="You do not have permission",
        )

    app.dependency_overrides[
        admin_tenants.platform_admin.dependency
    ] = deny_platform_admin

    try:
        with TestClient(app) as test_client:
            response = test_client.get("/api/v1/admin/tenants/")

        assert response.status_code == 403
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(original_overrides)

import asyncio
from uuid import uuid4

import pytest
from fastapi import Request
from fastapi.testclient import TestClient
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.api import tax_rates
from app.core import database
from app.core.config import settings
from app.main import app
from app.models.tenant import Tenant


@pytest.fixture
def database_sessions(monkeypatch):
    app_engine = create_async_engine(
        settings.database_url_app,
        poolclass=NullPool,
    )
    admin_engine = create_async_engine(
        settings.database_url_admin,
        poolclass=NullPool,
    )

    app_sessions = async_sessionmaker(
        app_engine,
        expire_on_commit=False,
    )
    admin_sessions = async_sessionmaker(
        admin_engine,
        expire_on_commit=False,
    )

    monkeypatch.setattr(database, "AppSessionLocal", app_sessions)

    yield admin_sessions

    asyncio.run(app_engine.dispose())
    asyncio.run(admin_engine.dispose())


@pytest.fixture
def tenant_context(database_sessions):
    tenant_id = uuid4()
    slug = f"tax-test-{uuid4().hex[:12]}"

    async def create_tenant():
        async with database_sessions() as session:
            session.add(
                Tenant(
                    id=tenant_id,
                    name="Tax Rate API Test",
                    slug=slug,
                    status="active",
                    plan="starter",
                    settings={"company": {"name": "Test Company"}},
                )
            )
            await session.commit()

    asyncio.run(create_tenant())

    yield {"tenant_id": tenant_id, "slug": slug}

    async def cleanup():
        async with database_sessions() as session:
            await session.execute(
                delete(Tenant).where(Tenant.id == tenant_id)
            )
            await session.commit()

    asyncio.run(cleanup())


@pytest.fixture
def client(tenant_context):
    original_overrides = app.dependency_overrides.copy()

    async def allow_tenant_admin(request: Request):
        request.state.tenant_id = str(tenant_context["tenant_id"])
        return {
            "id": "test-tenant-admin",
            "email": "admin@example.com",
            "tenant_id": str(tenant_context["tenant_id"]),
            "role": "tenant_admin",
        }

    app.dependency_overrides[
        tax_rates.tenant_admin_dependency.dependency
    ] = allow_tenant_admin

    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(original_overrides)


def test_create_and_list_tax_rates(client):
    response = client.post(
        "/api/v1/proposal-tax-rates/",
        json={"name": "GST example", "percentage": "18"},
    )

    assert response.status_code == 201
    created = response.json()
    assert created["name"] == "GST example"
    assert float(created["percentage"]) == 18
    assert created["is_active"] is True

    list_response = client.get("/api/v1/proposal-tax-rates/")

    assert list_response.status_code == 200
    assert len(list_response.json()) == 1
    assert list_response.json()[0]["id"] == created["id"]


def test_update_and_deactivate_tax_rate(client):
    created = client.post(
        "/api/v1/proposal-tax-rates/",
        json={"name": "Initial rate", "percentage": "5"},
    ).json()

    response = client.patch(
        f"/api/v1/proposal-tax-rates/{created['id']}",
        json={
            "name": "Updated rate",
            "percentage": "12.5",
            "is_active": False,
        },
    )

    assert response.status_code == 200
    updated = response.json()
    assert updated["name"] == "Updated rate"
    assert float(updated["percentage"]) == 12.5
    assert updated["is_active"] is False


def test_tax_rate_update_preserves_other_tenant_settings(client):
    created = client.post(
        "/api/v1/proposal-tax-rates/",
        json={"name": "Standard rate", "percentage": "10"},
    ).json()

    response = client.patch(
        f"/api/v1/proposal-tax-rates/{created['id']}",
        json={"percentage": "15"},
    )

    assert response.status_code == 200


def test_unknown_tax_rate_returns_404(client):
    response = client.patch(
        f"/api/v1/proposal-tax-rates/{uuid4()}",
        json={"percentage": "10"},
    )

    assert response.status_code == 404


def test_invalid_tax_percentage_is_rejected(client):
    response = client.post(
        "/api/v1/proposal-tax-rates/",
        json={"name": "Invalid rate", "percentage": "101"},
    )

    assert response.status_code == 422

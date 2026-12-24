import asyncio
from uuid import uuid4

import pytest
from fastapi import Request
from fastapi.testclient import TestClient
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.api import inventory
from app.core import database
from app.core.config import settings
from app.main import app
from app.models.inventory import Material, Supplier, SupplierItem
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
    tenant_ids = [uuid4(), uuid4()]
    tenants = [
        Tenant(
            id=tenant_ids[0],
            name="Supplier API Test",
            slug=f"supplier-test-{uuid4().hex[:12]}",
            status="active",
            plan="starter",
            settings={"company": {"name": "Supplier Test"}},
        ),
        Tenant(
            id=tenant_ids[1],
            name="Supplier Isolation Test",
            slug=f"supplier-isolation-{uuid4().hex[:12]}",
            status="active",
            plan="starter",
            settings={"company": {"name": "Isolation Test"}},
        ),
    ]

    async def setup():
        async with database_sessions() as session:
            session.add_all(tenants)
            await session.commit()

    asyncio.run(setup())

    context = {
        "tenant_id": tenant_ids[0],
        "other_tenant_id": tenant_ids[1],
        "active_tenant_id": tenant_ids[0],
    }

    yield context

    async def cleanup():
        async with database_sessions() as session:
            await session.execute(
                delete(SupplierItem).where(
                    SupplierItem.tenant_id.in_(tenant_ids)
                )
            )
            await session.execute(
                delete(Supplier).where(
                    Supplier.tenant_id.in_(tenant_ids)
                )
            )
            await session.execute(
                delete(Material).where(
                    Material.tenant_id.in_(tenant_ids)
                )
            )
            await session.execute(
                delete(Tenant).where(Tenant.id.in_(tenant_ids))
            )
            await session.commit()

    asyncio.run(cleanup())


@pytest.fixture
def client(tenant_context):
    original_overrides = app.dependency_overrides.copy()

    async def allow_tenant_user(request: Request):
        active_tenant = str(tenant_context["active_tenant_id"])
        request.state.tenant_id = active_tenant

        return {
            "id": "test-tenant-admin",
            "email": "admin@example.com",
            "tenant_id": active_tenant,
            "role": "tenant_admin",
        }

    app.dependency_overrides[
        inventory.admin_dependency.dependency
    ] = allow_tenant_user

    app.dependency_overrides[
        inventory.view_dependency.dependency
    ] = allow_tenant_user

    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(original_overrides)


def test_supplier_create_list_get_update(client):
    created_response = client.post(
        "/api/v1/inventory/suppliers",
        json={
            "name": "ABC Solar Supplies",
            "contact_person": "Ramesh",
            "email": "ramesh@example.com",
            "phone": "9876543210",
            "address": "Bengaluru",
        },
    )

    assert created_response.status_code == 201
    created = created_response.json()

    assert created["name"] == "ABC Solar Supplies"
    assert created["is_active"] is True

    supplier_id = created["id"]

    list_response = client.get("/api/v1/inventory/suppliers")
    assert list_response.status_code == 200
    assert len(list_response.json()) == 1

    get_response = client.get(
        f"/api/v1/inventory/suppliers/{supplier_id}"
    )
    assert get_response.status_code == 200
    assert get_response.json()["id"] == supplier_id

    update_response = client.patch(
        f"/api/v1/inventory/suppliers/{supplier_id}",
        json={
            "contact_person": "Suresh",
            "phone": "9988776655",
        },
    )

    assert update_response.status_code == 200
    assert update_response.json()["contact_person"] == "Suresh"
    assert update_response.json()["phone"] == "9988776655"


def test_duplicate_supplier_name_returns_409(client):
    payload = {"name": "Duplicate Supplier"}

    first = client.post("/api/v1/inventory/suppliers", json=payload)
    second = client.post("/api/v1/inventory/suppliers", json=payload)

    assert first.status_code == 201
    assert second.status_code == 409


def test_unknown_supplier_returns_404(client):
    response = client.get(
        f"/api/v1/inventory/suppliers/{uuid4()}"
    )

    assert response.status_code == 404


def test_supplier_isolation_between_tenants(client, tenant_context):
    created = client.post(
        "/api/v1/inventory/suppliers",
        json={"name": "Tenant One Supplier"},
    )

    assert created.status_code == 201
    supplier_id = created.json()["id"]

    tenant_context["active_tenant_id"] = (
        tenant_context["other_tenant_id"]
    )

    response = client.get(
        f"/api/v1/inventory/suppliers/{supplier_id}"
    )

    assert response.status_code == 404

    list_response = client.get("/api/v1/inventory/suppliers")
    assert list_response.status_code == 200
    assert list_response.json() == []


# SUPPLIER_ITEM_INTEGRATION_TESTS


def create_test_supplier(client, name):
    response = client.post(
        "/api/v1/inventory/suppliers",
        json={"name": name},
    )
    assert response.status_code == 201, response.text
    return response.json()


def create_test_material(client, sku):
    response = client.post(
        "/api/v1/inventory/materials",
        json={
            "sku": sku,
            "name": "Solar Panel 550W",
            "category": "Solar Module",
            "make": "Test Manufacturer",
            "unit_of_measure": "unit",
            "is_serialized": False,
            "warranty_months": 120,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_material_can_have_multiple_suppliers(client):
    supplier_one = create_test_supplier(client, "Supplier One")
    supplier_two = create_test_supplier(client, "Supplier Two")
    material = create_test_material(client, "PANEL-550-MULTI")

    payload_one = {
        "material_id": material["id"],
        "supplier_sku": "SUP1-P550",
        "unit_cost": "12500.000",
        "currency": "INR",
        "lead_time_days": 7,
    }

    first = client.post(
        f"/api/v1/inventory/suppliers/{supplier_one['id']}/items",
        json=payload_one,
    )
    assert first.status_code == 201, first.text
    first_item = first.json()

    second = client.post(
        f"/api/v1/inventory/suppliers/{supplier_two['id']}/items",
        json={
            "material_id": material["id"],
            "supplier_sku": "SUP2-P550",
            "unit_cost": "12100.000",
            "currency": "INR",
            "lead_time_days": 10,
        },
    )
    assert second.status_code == 201, second.text

    assert first_item["material_id"] == material["id"]
    assert first_item["supplier_id"] == supplier_one["id"]
    assert second.json()["material_id"] == material["id"]
    assert second.json()["supplier_id"] == supplier_two["id"]

    duplicate = client.post(
        f"/api/v1/inventory/suppliers/{supplier_one['id']}/items",
        json=payload_one,
    )
    assert duplicate.status_code == 409

    listing = client.get(
        f"/api/v1/inventory/suppliers/{supplier_one['id']}/items"
    )
    assert listing.status_code == 200
    assert len(listing.json()) == 1


def test_supplier_item_update(client):
    supplier = create_test_supplier(client, "Update Supplier")
    material = create_test_material(client, "PANEL-550-UPDATE")

    created = client.post(
        f"/api/v1/inventory/suppliers/{supplier['id']}/items",
        json={
            "material_id": material["id"],
            "supplier_sku": "OLD-SKU",
            "unit_cost": "12500.000",
            "currency": "INR",
            "lead_time_days": 7,
        },
    )
    assert created.status_code == 201, created.text

    item_id = created.json()["id"]

    updated = client.patch(
        f"/api/v1/inventory/suppliers/{supplier['id']}/items/{item_id}",
        json={
            "supplier_sku": "NEW-SKU",
            "unit_cost": "11900.000",
            "currency": "INR",
            "lead_time_days": 5,
        },
    )

    assert updated.status_code == 200, updated.text
    data = updated.json()
    assert data["supplier_sku"] == "NEW-SKU"
    assert float(data["unit_cost"]) == 11900.0
    assert data["currency"] == "INR"
    assert data["lead_time_days"] == 5


@pytest.mark.parametrize(
    "role",
    ["sales", "read_only", "project_manager"],
)
def test_non_admin_cannot_write_supplier_items(
    client, tenant_context, role
):
    supplier = create_test_supplier(client, f"Role Test Supplier {role}")
    material = create_test_material(client, f"ROLE-TEST-{role.upper()}")

    created = client.post(
        f"/api/v1/inventory/suppliers/{supplier['id']}/items",
        json={"material_id": material["id"], "currency": "INR"},
    )
    assert created.status_code == 201, created.text
    item_id = created.json()["id"]

    async def allow_non_admin(request: Request):
        active_tenant = str(tenant_context["active_tenant_id"])
        request.state.tenant_id = active_tenant
        return {
            "id": f"test-{role}",
            "email": f"{role}@example.com",
            "tenant_id": active_tenant,
            "role": role,
        }

    app.dependency_overrides[
        inventory.admin_dependency.dependency
    ] = allow_non_admin
    app.dependency_overrides[
        inventory.view_dependency.dependency
    ] = allow_non_admin

    create_response = client.post(
        f"/api/v1/inventory/suppliers/{supplier['id']}/items",
        json={"material_id": material["id"], "currency": "INR"},
    )
    assert create_response.status_code == 403, create_response.text

    update_response = client.patch(
        f"/api/v1/inventory/suppliers/{supplier['id']}/items/{item_id}",
        json={"supplier_sku": "NOT-AUTHORIZED"},
    )
    assert update_response.status_code == 403, update_response.text


def test_supplier_item_tenant_isolation(client, tenant_context):
    supplier = create_test_supplier(client, "Tenant One Supplier")
    material = create_test_material(client, "PANEL-TENANT-ONE")

    created = client.post(
        f"/api/v1/inventory/suppliers/{supplier['id']}/items",
        json={"material_id": material["id"], "currency": "INR"},
    )
    assert created.status_code == 201, created.text

    tenant_context["active_tenant_id"] = (
        tenant_context["other_tenant_id"]
    )

    other_supplier = create_test_supplier(client, "Tenant Two Supplier")

    cross_tenant_material = client.post(
        f"/api/v1/inventory/suppliers/{other_supplier['id']}/items",
        json={"material_id": material["id"], "currency": "INR"},
    )
    assert cross_tenant_material.status_code == 404

    hidden_supplier = client.get(
        f"/api/v1/inventory/suppliers/{supplier['id']}/items"
    )
    assert hidden_supplier.status_code == 404

    other_listing = client.get(
        f"/api/v1/inventory/suppliers/{other_supplier['id']}/items"
    )
    assert other_listing.status_code == 200
    assert other_listing.json() == []

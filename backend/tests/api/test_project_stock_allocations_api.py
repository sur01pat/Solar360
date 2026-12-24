import asyncio
from decimal import Decimal
from uuid import uuid4

import pytest
from fastapi import Request
from fastapi.testclient import TestClient
from sqlalchemy import delete, update, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core import database
from app.core.config import settings
from app.core.security import get_current_user
from app.main import app
from app.models.customer import Customer
from app.models.inventory import (
    Material,
    MaterialSerial,
    ProjectStockAllocation,
    ProjectStockAllocationSerial,
    StockBalance,
    StockMovement,
    Warehouse,
)
from app.models.project import Project
from app.models.tenant import Tenant
from app.models.user import User


@pytest.fixture
def allocation_api_context(monkeypatch):
    tenant_id = uuid4()
    user_id = uuid4()
    second_manager_id = uuid4()
    customer_id = uuid4()
    project_id = uuid4()
    second_project_id = uuid4()
    material_id = uuid4()
    warehouse_id = uuid4()
    cognito_sub = f"allocation-api-{uuid4()}"

    app_engine = create_async_engine(
        settings.database_url_app,
        poolclass=NullPool,
    )
    admin_engine = create_async_engine(
        settings.database_url_admin,
        poolclass=NullPool,
    )

    AppSession = async_sessionmaker(app_engine, expire_on_commit=False)
    AdminSession = async_sessionmaker(admin_engine, expire_on_commit=False)

    monkeypatch.setattr(database, "AppSessionLocal", AppSession)

    async def setup():
        async with AdminSession() as db:
            db.add(
                Tenant(
                    id=tenant_id,
                    name="Allocation API Test",
                    slug=f"allocation-api-{tenant_id.hex[:12]}",
                    status="active",
                    plan="test",
                    settings={},
                )
            )
            await db.flush()

            db.add_all([
                Customer(
                    id=customer_id,
                    tenant_id=tenant_id,
                    name="Allocation API Customer",
                ),
                User(
                    id=user_id,
                    tenant_id=tenant_id,
                    cognito_sub=cognito_sub,
                    email=f"allocation-api-{user_id}@example.com",
                    role="tenant_admin",
                    is_active=True,
                ),
                User(
                    id=second_manager_id,
                    tenant_id=tenant_id,
                    cognito_sub=f"allocation-api-manager-{second_manager_id}",
                    email=f"allocation-api-manager-{second_manager_id}@example.com",
                    role="project_manager",
                    is_active=True,
                ),
                Warehouse(
                    id=warehouse_id,
                    tenant_id=tenant_id,
                    name="Allocation API Warehouse",
                    is_default=True,
                    is_active=True,
                ),
                Material(
                    id=material_id,
                    tenant_id=tenant_id,
                    sku=f"API-{material_id.hex[:10]}",
                    name="API Test Solar Module",
                    category="Solar Module",
                    unit_of_measure="unit",
                    is_serialized=False,
                    is_active=True,
                ),
            ])
            await db.flush()

            db.add_all([
                Project(
                    id=project_id,
                    tenant_id=tenant_id,
                    customer_id=customer_id,
                    project_manager_id=user_id,
                    project_number=f"API-{project_id.hex[:8]}",
                    name="Allocation API Project",
                    status="In Progress",
                ),
                Project(
                    id=second_project_id,
                    tenant_id=tenant_id,
                    customer_id=customer_id,
                    project_manager_id=second_manager_id,
                    project_number=f"API-{second_project_id.hex[:8]}",
                    name="Other Manager Project",
                    status="In Progress",
                ),
                StockBalance(
                    tenant_id=tenant_id,
                    material_id=material_id,
                    warehouse_id=warehouse_id,
                    quantity_on_hand=Decimal("100"),
                    quantity_allocated=Decimal("0"),
                ),
            ])
            await db.commit()

    asyncio.run(setup())

    context = {
        "tenant_id": tenant_id,
        "user_id": user_id,
        "cognito_sub": cognito_sub,
        "project_id": project_id,
        "second_project_id": second_project_id,
        "AdminSession": AdminSession,
        "material_id": material_id,
        "warehouse_id": warehouse_id,
        "role": "tenant_admin",
    }

    yield context

    async def cleanup():
        async with AdminSession() as db:
            await db.execute(
                delete(ProjectStockAllocationSerial).where(
                    ProjectStockAllocationSerial.tenant_id == tenant_id
                )
            )
            await db.execute(
                delete(ProjectStockAllocation).where(
                    ProjectStockAllocation.tenant_id == tenant_id
                )
            )
            await db.execute(
                delete(StockMovement).where(
                    StockMovement.tenant_id == tenant_id
                )
            )
            await db.execute(
                delete(MaterialSerial).where(
                    MaterialSerial.tenant_id == tenant_id
                )
            )
            await db.execute(
                delete(StockBalance).where(
                    StockBalance.tenant_id == tenant_id
                )
            )
            await db.execute(
                delete(Project).where(Project.tenant_id == tenant_id)
            )
            await db.execute(
                delete(Material).where(Material.tenant_id == tenant_id)
            )
            await db.execute(
                delete(Warehouse).where(Warehouse.tenant_id == tenant_id)
            )
            await db.execute(
                delete(Customer).where(Customer.tenant_id == tenant_id)
            )
            await db.execute(
                delete(User).where(User.tenant_id == tenant_id)
            )
            await db.execute(
                delete(Tenant).where(Tenant.id == tenant_id)
            )
            await db.commit()

        await app_engine.dispose()
        await admin_engine.dispose()

    asyncio.run(cleanup())


@pytest.fixture
def allocation_api_client(allocation_api_context):
    context = allocation_api_context
    original_overrides = app.dependency_overrides.copy()

    def authenticate(request: Request):
        request.state.tenant_id = str(context["tenant_id"])
        return {
            "id": context["cognito_sub"],
            "email": f"allocation-api-{context['user_id']}@example.com",
            "tenant_id": str(context["tenant_id"]),
            "role": context["role"],
        }

    app.dependency_overrides[get_current_user] = authenticate

    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(original_overrides)


def test_project_stock_allocation_api_workflow(
    allocation_api_client,
    allocation_api_context,
):
    client = allocation_api_client
    context = allocation_api_context

    create_response = client.post(
        f"/api/v1/inventory/projects/{context['project_id']}/allocations",
        json={
            "material_id": str(context["material_id"]),
            "warehouse_id": str(context["warehouse_id"]),
            "quantity": "10",
        },
    )
    assert create_response.status_code == 201, create_response.text

    allocation = create_response.json()
    allocation_id = allocation["id"]

    assert allocation["quantity_allocated"] == "10.000"
    assert allocation["quantity_issued"] == "0.000"
    assert allocation["quantity_released"] == "0.000"
    assert allocation["status"] == "Active"

    list_response = client.get(
        "/api/v1/inventory/allocations",
        params={"project_id": str(context["project_id"])},
    )
    assert list_response.status_code == 200, list_response.text
    assert len(list_response.json()) == 1
    assert list_response.json()[0]["id"] == allocation_id

    issue_response = client.post(
        f"/api/v1/inventory/allocations/{allocation_id}/issue",
        json={"quantity": "4"},
    )
    assert issue_response.status_code == 200, issue_response.text

    issued = issue_response.json()
    assert issued["quantity_issued"] == "4.000"
    assert issued["status"] == "Partially Issued"

    release_response = client.post(
        f"/api/v1/inventory/allocations/{allocation_id}/release",
        json={"quantity": "2"},
    )
    assert release_response.status_code == 200, release_response.text

    released = release_response.json()
    assert released["quantity_released"] == "2.000"
    assert released["quantity_issued"] == "4.000"

    # Sales can view allocations but cannot create them.
    context["role"] = "sales"

    sales_list = client.get("/api/v1/inventory/allocations")
    assert sales_list.status_code == 200, sales_list.text

    sales_create = client.post(
        f"/api/v1/inventory/projects/{context['project_id']}/allocations",
        json={
            "material_id": str(context["material_id"]),
            "warehouse_id": str(context["warehouse_id"]),
            "quantity": "1",
        },
    )
    assert sales_create.status_code == 403, sales_create.text

    # Read-only users can view allocations but cannot issue or release.
    context["role"] = "read_only"

    readonly_list = client.get("/api/v1/inventory/allocations")
    assert readonly_list.status_code == 200, readonly_list.text

    readonly_issue = client.post(
        f"/api/v1/inventory/allocations/{allocation_id}/issue",
        json={"quantity": "1"},
    )
    assert readonly_issue.status_code == 403, readonly_issue.text

    readonly_release = client.post(
        f"/api/v1/inventory/allocations/{allocation_id}/release",
        json={"quantity": "1"},
    )
    assert readonly_release.status_code == 403, readonly_release.text


def test_project_manager_can_allocate_only_to_assigned_projects(
    allocation_api_client,
    allocation_api_context,
):
    client = allocation_api_client
    context = allocation_api_context

    async def set_project_manager_role():
        async with context["AdminSession"]() as db:
            await db.execute(
                update(User)
                .where(User.id == context["user_id"])
                .values(role="project_manager")
            )
            await db.commit()

    asyncio.run(set_project_manager_role())
    context["role"] = "project_manager"

    payload = {
        "material_id": str(context["material_id"]),
        "warehouse_id": str(context["warehouse_id"]),
        "quantity": "5",
    }

    # The current Project Manager is assigned to this project.
    assigned_response = client.post(
        f"/api/v1/inventory/projects/{context['project_id']}/allocations",
        json=payload,
    )
    assert assigned_response.status_code == 201, assigned_response.text

    # This project belongs to a different Project Manager.
    unassigned_response = client.post(
        f"/api/v1/inventory/projects/{context['second_project_id']}/allocations",
        json=payload,
    )
    assert unassigned_response.status_code == 403, unassigned_response.text

def test_closed_projects_reject_new_allocations_but_preserve_history(
    allocation_api_client,
    allocation_api_context,
):
    client = allocation_api_client
    context = allocation_api_context

    payload = {
        "material_id": str(context["material_id"]),
        "warehouse_id": str(context["warehouse_id"]),
        "quantity": "10",
    }

    # Create an allocation while the project is active.
    initial = client.post(
        f"/api/v1/inventory/projects/{context['project_id']}/allocations",
        json=payload,
    )
    assert initial.status_code == 201, initial.text
    allocation_id = initial.json()["id"]

    async def update_project_status(status):
        async with context["AdminSession"]() as db:
            await db.execute(
                update(Project)
                .where(Project.id == context["project_id"])
                .values(status=status)
            )
            await db.commit()

    for status in ("Completed", "Commissioned"):
        asyncio.run(update_project_status(status))

        rejected = client.post(
            f"/api/v1/inventory/projects/{context['project_id']}/allocations",
            json=payload,
        )
        assert rejected.status_code == 409, rejected.text
        assert rejected.json()["detail"] == (
            "New allocations are not allowed for completed or commissioned projects"
        )

        # Existing allocation history must remain visible.
        history = client.get(
            "/api/v1/inventory/allocations",
            params={"project_id": str(context["project_id"])},
        )
        assert history.status_code == 200, history.text
        assert any(
            item["id"] == allocation_id
            for item in history.json()
        )


def test_cross_tenant_allocation_api_isolation(
    allocation_api_client,
    allocation_api_context,
):
    client = allocation_api_client
    context = allocation_api_context

    tenant_b_id = uuid4()
    user_b_id = uuid4()
    customer_b_id = uuid4()
    project_b_id = uuid4()
    material_b_id = uuid4()
    warehouse_b_id = uuid4()
    allocation_b_id = uuid4()
    cognito_b = f"allocation-api-tenant-b-{uuid4()}"

    async def create_tenant_b_allocation():
        async with context["AdminSession"]() as db:
            db.add(
                Tenant(
                    id=tenant_b_id,
                    name="Allocation API Tenant B",
                    slug=f"allocation-api-b-{tenant_b_id.hex[:12]}",
                    status="active",
                    plan="test",
                    settings={},
                )
            )
            await db.flush()

            db.add_all([
                User(
                    id=user_b_id,
                    tenant_id=tenant_b_id,
                    cognito_sub=cognito_b,
                    email=f"allocation-api-b-{user_b_id}@example.com",
                    role="tenant_admin",
                    is_active=True,
                ),
                Customer(
                    id=customer_b_id,
                    tenant_id=tenant_b_id,
                    name="Tenant B Customer",
                ),
                Warehouse(
                    id=warehouse_b_id,
                    tenant_id=tenant_b_id,
                    name="Tenant B Warehouse",
                    is_default=True,
                    is_active=True,
                ),
                Material(
                    id=material_b_id,
                    tenant_id=tenant_b_id,
                    sku=f"API-B-{material_b_id.hex[:10]}",
                    name="Tenant B Solar Module",
                    category="Solar Module",
                    unit_of_measure="unit",
                    is_serialized=False,
                    is_active=True,
                ),
            ])
            await db.flush()

            db.add(
                Project(
                    id=project_b_id,
                    tenant_id=tenant_b_id,
                    customer_id=customer_b_id,
                    project_manager_id=user_b_id,
                    project_number=f"API-B-{project_b_id.hex[:8]}",
                    name="Tenant B Project",
                    status="In Progress",
                )
            )
            await db.flush()

            db.add(
                ProjectStockAllocation(
                    id=allocation_b_id,
                    tenant_id=tenant_b_id,
                    project_id=project_b_id,
                    material_id=material_b_id,
                    warehouse_id=warehouse_b_id,
                    quantity_allocated=Decimal("10"),
                    quantity_issued=Decimal("0"),
                    quantity_released=Decimal("0"),
                    status="Active",
                    performed_by_user_id=user_b_id,
                )
            )
            await db.commit()

    async def cleanup_tenant_b():
        async with context["AdminSession"]() as db:
            await db.execute(
                delete(ProjectStockAllocationSerial).where(
                    ProjectStockAllocationSerial.tenant_id == tenant_b_id
                )
            )
            await db.execute(
                delete(ProjectStockAllocation).where(
                    ProjectStockAllocation.tenant_id == tenant_b_id
                )
            )
            await db.execute(
                delete(Project).where(Project.tenant_id == tenant_b_id)
            )
            await db.execute(
                delete(Material).where(Material.tenant_id == tenant_b_id)
            )
            await db.execute(
                delete(Warehouse).where(Warehouse.tenant_id == tenant_b_id)
            )
            await db.execute(
                delete(Customer).where(Customer.tenant_id == tenant_b_id)
            )
            await db.execute(
                delete(User).where(User.tenant_id == tenant_b_id)
            )
            await db.execute(
                delete(Tenant).where(Tenant.id == tenant_b_id)
            )
            await db.commit()

    asyncio.run(create_tenant_b_allocation())

    try:
        # Tenant A must not see Tenant B's allocation.
        listing = client.get("/api/v1/inventory/allocations")
        assert listing.status_code == 200, listing.text
        assert all(
            item["id"] != str(allocation_b_id)
            for item in listing.json()
        )

        # Tenant A must not issue Tenant B's allocation.
        issue = client.post(
            f"/api/v1/inventory/allocations/{allocation_b_id}/issue",
            json={"quantity": "1"},
        )
        assert issue.status_code == 404, issue.text
        assert issue.json()["detail"] == "Allocation not found"

        # Tenant A must not release Tenant B's allocation.
        release = client.post(
            f"/api/v1/inventory/allocations/{allocation_b_id}/release",
            json={"quantity": "1"},
        )
        assert release.status_code == 404, release.text
        assert release.json()["detail"] == "Allocation not found"

    finally:
        asyncio.run(cleanup_tenant_b())


def test_allocation_quantity_limits_api(
    allocation_api_client,
    allocation_api_context,
):
    client = allocation_api_client
    context = allocation_api_context

    project_url = (
        f"/api/v1/inventory/projects/{context['project_id']}/allocations"
    )

    payload = {
        "material_id": str(context["material_id"]),
        "warehouse_id": str(context["warehouse_id"]),
        "quantity": "10",
    }

    # Zero quantity must be rejected.
    zero_response = client.post(
        project_url,
        json={**payload, "quantity": "0"},
    )
    assert zero_response.status_code == 422, zero_response.text

    # Create a valid allocation.
    create_response = client.post(project_url, json=payload)
    assert create_response.status_code == 201, create_response.text

    allocation_id = create_response.json()["id"]
    action_url = f"/api/v1/inventory/allocations/{allocation_id}"

    # Issuing more than the remaining allocation must fail.
    issue_response = client.post(
        f"{action_url}/issue",
        json={"quantity": "11"},
    )
    assert issue_response.status_code == 409, issue_response.text
    assert issue_response.json()["detail"] == (
        "Issue quantity exceeds remaining allocation"
    )

    # Releasing more than the remaining allocation must fail.
    release_response = client.post(
        f"{action_url}/release",
        json={"quantity": "11"},
    )
    assert release_response.status_code == 409, release_response.text
    assert release_response.json()["detail"] == (
        "Release quantity exceeds remaining allocation"
    )

    # Rejected operations must not alter allocation quantities.
    history = client.get(
        "/api/v1/inventory/allocations",
        params={"project_id": str(context["project_id"])},
    )
    assert history.status_code == 200, history.text

    allocation = next(
        item for item in history.json()
        if item["id"] == allocation_id
    )
    assert allocation["quantity_allocated"] == "10.000"
    assert allocation["quantity_issued"] == "0.000"
    assert allocation["quantity_released"] == "0.000"
    assert allocation["status"] == "Active"


def test_serialized_allocation_api_workflow(
    allocation_api_client,
    allocation_api_context,
):
    client = allocation_api_client
    context = allocation_api_context

    serialized_material_id = uuid4()
    serial_ids = [uuid4(), uuid4(), uuid4()]

    async def create_serialized_stock():
        async with context["AdminSession"]() as db:
            db.add(
                Material(
                    id=serialized_material_id,
                    tenant_id=context["tenant_id"],
                    sku=f"SERIAL-{serialized_material_id.hex[:10]}",
                    name="Serialized API Test Module",
                    category="Solar Module",
                    unit_of_measure="unit",
                    is_serialized=True,
                    is_active=True,
                )
            )
            await db.flush()

            db.add(
                StockBalance(
                    tenant_id=context["tenant_id"],
                    material_id=serialized_material_id,
                    warehouse_id=context["warehouse_id"],
                    quantity_on_hand=Decimal("3"),
                    quantity_allocated=Decimal("0"),
                )
            )

            db.add_all([
                MaterialSerial(
                    id=serial_id,
                    tenant_id=context["tenant_id"],
                    material_id=serialized_material_id,
                    warehouse_id=context["warehouse_id"],
                    serial_number=f"SERIAL-API-{serial_id.hex[:12]}",
                    status="In Stock",
                )
                for serial_id in serial_ids
            ])
            await db.commit()

    async def read_serial_statuses():
        async with context["AdminSession"]() as db:
            result = await db.execute(
                select(MaterialSerial).where(
                    MaterialSerial.id.in_(serial_ids)
                )
            )
            return {
                serial.id: serial.status
                for serial in result.scalars().all()
            }

    asyncio.run(create_serialized_stock())

    try:
        create_response = client.post(
            f"/api/v1/inventory/projects/{context['project_id']}/allocations",
            json={
                "material_id": str(serialized_material_id),
                "warehouse_id": str(context["warehouse_id"]),
                "quantity": "3",
                "serial_ids": [str(item) for item in serial_ids],
            },
        )
        assert create_response.status_code == 201, create_response.text

        allocation = create_response.json()
        allocation_id = allocation["id"]
        assert allocation["quantity_allocated"] == "3.000"
        assert allocation["status"] == "Active"

        listing = client.get(
            "/api/v1/inventory/allocations",
            params={"project_id": str(context["project_id"])},
        )
        assert listing.status_code == 200, listing.text
        listed_allocation = next(
            item for item in listing.json() if item["id"] == allocation_id
        )
        assert set(listed_allocation["serial_ids"]) == {
            str(item) for item in serial_ids
        }

        statuses = asyncio.run(read_serial_statuses())
        assert all(statuses[item] == "Allocated" for item in serial_ids)

        issue_response = client.post(
            f"/api/v1/inventory/allocations/{allocation_id}/issue",
            json={
                "quantity": "1",
                "serial_ids": [str(serial_ids[0])],
            },
        )
        assert issue_response.status_code == 200, issue_response.text
        assert issue_response.json()["quantity_issued"] == "1.000"

        statuses = asyncio.run(read_serial_statuses())
        assert statuses[serial_ids[0]] == "Issued"
        assert statuses[serial_ids[1]] == "Allocated"
        assert statuses[serial_ids[2]] == "Allocated"

        listing = client.get(
            "/api/v1/inventory/allocations",
            params={"project_id": str(context["project_id"])},
        )
        assert listing.status_code == 200, listing.text
        listed_allocation = next(
            item for item in listing.json() if item["id"] == allocation_id
        )
        assert set(listed_allocation["serial_ids"]) == {
            str(serial_ids[1]),
            str(serial_ids[2]),
        }

        release_response = client.post(
            f"/api/v1/inventory/allocations/{allocation_id}/release",
            json={
                "quantity": "1",
                "serial_ids": [str(serial_ids[1])],
            },
        )
        assert release_response.status_code == 200, release_response.text

        released = release_response.json()
        assert released["quantity_issued"] == "1.000"
        assert released["quantity_released"] == "1.000"
        assert released["status"] == "Partially Issued"

        statuses = asyncio.run(read_serial_statuses())
        assert statuses[serial_ids[0]] == "Issued"
        assert statuses[serial_ids[1]] == "In Stock"
        assert statuses[serial_ids[2]] == "Allocated"

    finally:
        # Allocation history and serial links are removed by fixture cleanup.
        pass

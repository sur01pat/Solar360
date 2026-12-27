import asyncio
from uuid import UUID, uuid4

import pytest
from fastapi import Request
from fastapi.testclient import TestClient
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core import database
from app.core.config import settings
from app.core.security import get_current_user
from app.main import app
from app.models.customer import Customer
from app.models.equipment_asset import EquipmentAsset
from app.models.project import Milestone, Project, ProjectTask
from app.models.tenant import Tenant
from app.models.user import User


@pytest.fixture
def project_database_sessions(monkeypatch):
    app_engine = create_async_engine(
        settings.database_url_app, poolclass=NullPool
    )
    admin_engine = create_async_engine(
        settings.database_url_admin, poolclass=NullPool
    )

    app_sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    admin_sessions = async_sessionmaker(admin_engine, expire_on_commit=False)

    monkeypatch.setattr(database, "AppSessionLocal", app_sessions)

    yield admin_sessions

    asyncio.run(app_engine.dispose())
    asyncio.run(admin_engine.dispose())


@pytest.fixture
def project_context(project_database_sessions):
    tenant_id = uuid4()
    other_tenant_id = uuid4()
    customer_id = uuid4()
    other_customer_id = uuid4()
    manager_id = uuid4()
    other_user_id = uuid4()
    manager_sub = f"project-manager-{uuid4()}"

    async def create_records():
        async with project_database_sessions() as session:
            session.add_all([
                Tenant(
                    id=tenant_id,
                    name="Project Test Tenant",
                    slug=f"project-test-{tenant_id.hex[:12]}",
                    status="active",
                    plan="test",
                    settings={},
                ),
                Tenant(
                    id=other_tenant_id,
                    name="Other Project Tenant",
                    slug=f"other-project-{other_tenant_id.hex[:12]}",
                    status="active",
                    plan="test",
                    settings={},
                ),
            ])
            await session.flush()

            session.add_all([
                Customer(
                    id=customer_id,
                    tenant_id=tenant_id,
                    name="Project Test Customer",
                ),
                Customer(
                    id=other_customer_id,
                    tenant_id=other_tenant_id,
                    name="Other Project Customer",
                ),
                User(
                    id=manager_id,
                    tenant_id=tenant_id,
                    cognito_sub=manager_sub,
                    email=f"manager-{tenant_id.hex[:8]}@example.com",
                    role="project_manager",
                    is_active=True,
                ),
                User(
                    id=other_user_id,
                    tenant_id=other_tenant_id,
                    cognito_sub=f"other-user-{uuid4()}",
                    email=f"other-{other_tenant_id.hex[:8]}@example.com",
                    role="project_manager",
                    is_active=True,
                ),
            ])
            await session.commit()

    asyncio.run(create_records())

    yield {
        "tenant_id": tenant_id,
        "other_tenant_id": other_tenant_id,
        "customer_id": customer_id,
        "other_customer_id": other_customer_id,
        "manager_id": manager_id,
        "other_user_id": other_user_id,
        "manager_sub": manager_sub,
    }

    async def cleanup():
        async with project_database_sessions() as session:
            tenant_ids = [tenant_id, other_tenant_id]

            await session.execute(
                delete(ProjectTask).where(
                    ProjectTask.tenant_id.in_(tenant_ids)
                )
            )
            await session.execute(
                delete(Milestone).where(
                    Milestone.tenant_id.in_(tenant_ids)
                )
            )
            await session.execute(
                delete(EquipmentAsset).where(
                    EquipmentAsset.tenant_id.in_(tenant_ids)
                )
            )
            await session.execute(
                delete(Project).where(
                    Project.tenant_id.in_(tenant_ids)
                )
            )
            await session.execute(
                delete(Customer).where(
                    Customer.tenant_id.in_(tenant_ids)
                )
            )
            await session.execute(
                delete(User).where(User.tenant_id.in_(tenant_ids))
            )
            await session.execute(
                delete(Tenant).where(Tenant.id.in_(tenant_ids))
            )
            await session.commit()

    asyncio.run(cleanup())


@pytest.fixture
def project_client(project_context):
    original_overrides = app.dependency_overrides.copy()

    def allow_project_access(request: Request):
        request.state.tenant_id = str(project_context["tenant_id"])
        return {
            "id": project_context["manager_sub"],
            "tenant_id": str(project_context["tenant_id"]),
            "role": "project_manager",
        }

    app.dependency_overrides[get_current_user] = allow_project_access

    with TestClient(app) as client:
        yield client

    app.dependency_overrides.clear()
    app.dependency_overrides.update(original_overrides)


def create_project(client, context, number, name):
    response = client.post(
        "/api/v1/projects",
        json={
            "customer_id": str(context["customer_id"]),
            "project_number": number,
            "name": name,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_commissioning_rejected_with_incomplete_mandatory_milestones(
    project_client, project_context, project_database_sessions
):
    client = project_client
    context = project_context

    project = create_project(
        client, context, "PRJ-TEST-001", "Commissioning Test"
    )

    async def add_incomplete_milestone():
        async with project_database_sessions() as session:
            session.add(
                Milestone(
                    tenant_id=context["tenant_id"],
                    project_id=UUID(project["id"]),
                    name="Installation",
                    sequence=1,
                    is_mandatory=True,
                    status="Pending",
                )
            )
            await session.commit()

    asyncio.run(add_incomplete_milestone())

    response = client.patch(
        f"/api/v1/projects/{project['id']}",
        json={"status": "Commissioned"},
    )

    assert response.status_code == 409, response.text
    assert response.json()["detail"] == (
        "Project cannot be commissioned until all mandatory milestones are complete"
    )


def test_task_assignment_rejects_user_from_another_tenant(
    project_client, project_context, project_database_sessions
):
    client = project_client
    context = project_context

    project = create_project(
        client, context, "PRJ-TEST-002", "Assignment Test"
    )

    async def add_milestone():
        async with project_database_sessions() as session:
            milestone = Milestone(
                tenant_id=context["tenant_id"],
                project_id=UUID(project["id"]),
                name="Installation",
                sequence=1,
                is_mandatory=True,
                status="Pending",
            )
            session.add(milestone)
            await session.commit()
            await session.refresh(milestone)
            return milestone.id

    milestone_id = asyncio.run(add_milestone())

    response = client.post(
        f"/api/v1/projects/{project['id']}/milestones/{milestone_id}/tasks",
        json={
            "title": "Cross-tenant assignment test",
            "assigned_to_user_id": str(context["other_user_id"]),
        },
    )

    assert response.status_code == 400, response.text
    assert response.json()["detail"] == (
        "Task assignee must be an active user in this tenant"
    )


def test_project_search_returns_only_matching_tenant_projects(
    project_client, project_context, project_database_sessions
):
    client = project_client
    context = project_context

    create_project(
        client, context, "PRJ-SEARCH-001", "Solar Search Alpha"
    )

    async def create_other_tenant_project():
        async with project_database_sessions() as session:
            session.add(
                Project(
                    tenant_id=context["other_tenant_id"],
                    customer_id=context["other_customer_id"],
                    project_number="PRJ-SEARCH-002",
                    name="Solar Search Alpha Other Tenant",
                    status="Planning",
                )
            )
            await session.commit()

    asyncio.run(create_other_tenant_project())

    response = client.get(
        "/api/v1/projects",
        params={"search": "Solar Search Alpha"},
    )

    assert response.status_code == 200, response.text
    results = response.json()

    assert len(results) == 1
    assert results[0]["project_number"] == "PRJ-SEARCH-001"
    assert results[0]["name"] == "Solar Search Alpha"


def test_bulk_register_equipment_assets(
    project_client, project_context
):
    project = create_project(
        project_client,
        project_context,
        "PRJ-ASSET-001",
        "Equipment Asset Test",
    )

    response = project_client.post(
        f"/api/v1/projects/{project['id']}/assets/bulk",
        json={
            "assets": [
                {
                    "serial_number": "SOLAR-ASSET-001",
                    "installation_date": "2026-12-01",
                    "warranty_start_date": "2026-12-01",
                    "warranty_end_date": "2031-11-30",
                    "notes": "Test equipment",
                },
                {
                    "serial_number": "SOLAR-ASSET-002",
                    "installation_date": "2026-12-02",
                },
            ]
        },
    )

    assert response.status_code == 201, response.text
    assets = response.json()
    assert len(assets) == 2
    assert assets[0]["serial_number"] == "SOLAR-ASSET-001"
    assert assets[0]["warranty_end_date"] == "2031-11-30"
    assert assets[1]["serial_number"] == "SOLAR-ASSET-002"


def test_duplicate_equipment_serial_returns_422_with_conflicting_project(
    project_client, project_context
):
    first_project = create_project(
        project_client,
        project_context,
        "PRJ-ASSET-002",
        "Original Asset Project",
    )
    second_project = create_project(
        project_client,
        project_context,
        "PRJ-ASSET-003",
        "Conflicting Asset Project",
    )

    first_response = project_client.post(
        f"/api/v1/projects/{first_project['id']}/assets/bulk",
        json={"assets": [{"serial_number": "SOLAR-DUPLICATE-001"}]},
    )
    assert first_response.status_code == 201, first_response.text

    duplicate_response = project_client.post(
        f"/api/v1/projects/{second_project['id']}/assets/bulk",
        json={"assets": [{"serial_number": "SOLAR-DUPLICATE-001"}]},
    )

    assert duplicate_response.status_code == 422, duplicate_response.text
    detail = duplicate_response.json()["detail"]
    assert detail["serial_number"] == "SOLAR-DUPLICATE-001"
    assert detail["conflicting_project_id"] == first_project["id"]
    assert detail["conflicting_project"] == "Original Asset Project"

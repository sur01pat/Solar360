import asyncio
from datetime import date, timedelta
from decimal import Decimal
from uuid import uuid4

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
from app.models.inventory import Material, StockBalance, Warehouse
from app.models.lead import Lead
from app.models.project import Milestone, Project, ProjectTask
from app.models.site import Site
from app.models.survey import Survey
from app.models.tenant import Tenant
from app.models.user import User


@pytest.fixture
def dashboard_database_sessions(monkeypatch):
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
def dashboard_context(dashboard_database_sessions):
    tenant_id = uuid4()
    other_tenant_id = uuid4()
    customer_id = uuid4()
    other_customer_id = uuid4()
    sales_user_id = uuid4()
    other_sales_user_id = uuid4()
    manager_id = uuid4()
    other_manager_id = uuid4()
    engineer_id = uuid4()
    other_engineer_id = uuid4()
    engineer_sub = f'dashboard-engineer-{uuid4()}'
    survey_engineer_id = uuid4()
    other_survey_engineer_id = uuid4()
    survey_engineer_sub = f'dashboard-surveyor-{uuid4()}'
    site_id = uuid4()
    manager_sub = f'dashboard-manager-{uuid4()}'
    material_id = uuid4()
    other_material_id = uuid4()
    warehouse_id = uuid4()
    other_warehouse_id = uuid4()
    sales_sub = f"dashboard-sales-{uuid4()}"

    async def create_records():
        async with dashboard_database_sessions() as session:
            session.add_all([
                Tenant(
                    id=tenant_id,
                    name="Dashboard Test Tenant",
                    slug=f"dashboard-test-{tenant_id.hex[:12]}",
                    status="active",
                    plan="test",
                    settings={},
                ),
                Tenant(
                    id=other_tenant_id,
                    name="Other Dashboard Tenant",
                    slug=f"other-dashboard-{other_tenant_id.hex[:12]}",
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
                    name="Dashboard Test Customer",
                ),
                Customer(
                    id=other_customer_id,
                    tenant_id=other_tenant_id,
                    name="Other Tenant Customer",
                ),
            ])
            session.add_all([
                User(
                    id=sales_user_id,
                    tenant_id=tenant_id,
                    cognito_sub=sales_sub,
                    email=f"sales-{tenant_id.hex[:8]}@example.com",
                    role="sales",
                    is_active=True,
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
                    id=engineer_id,
                    tenant_id=tenant_id,
                    cognito_sub=engineer_sub,
                    email=f"engineer-{tenant_id.hex[:8]}@example.com",
                    role="design_engineer",
                    is_active=True,
                ),
                User(
                    id=survey_engineer_id,
                    tenant_id=tenant_id,
                    cognito_sub=survey_engineer_sub,
                    email=f"surveyor-{tenant_id.hex[:8]}@example.com",
                    role="survey_engineer",
                    is_active=True,
                ),
                User(
                    id=other_survey_engineer_id,
                    tenant_id=tenant_id,
                    cognito_sub=f"other-surveyor-{uuid4()}",
                    email=f"other-surveyor-{tenant_id.hex[:8]}@example.com",
                    role="survey_engineer",
                    is_active=True,
                ),
                User(
                    id=other_engineer_id,
                    tenant_id=tenant_id,
                    cognito_sub=f"other-engineer-{uuid4()}",
                    email=f"other-engineer-{tenant_id.hex[:8]}@example.com",
                    role="design_engineer",
                    is_active=True,
                ),
                User(
                    id=other_manager_id,
                    tenant_id=tenant_id,
                    cognito_sub=f"other-manager-{uuid4()}",
                    email=f"other-manager-{tenant_id.hex[:8]}@example.com",
                    role="project_manager",
                    is_active=True,
                ),
                User(
                    id=other_sales_user_id,
                    tenant_id=other_tenant_id,
                    cognito_sub=f"other-sales-{uuid4()}",
                    email=f"other-sales-{other_tenant_id.hex[:8]}@example.com",
                    role="sales",
                    is_active=True,
                ),
            ])
            await session.flush()

            session.add(
                Site(
                    id=site_id,
                    tenant_id=tenant_id,
                    customer_id=customer_id,
                    address="Dashboard Test Site, Bengaluru",
                    attributes={},
                )
            )
            await session.flush()

            session.add_all([
                Survey(
                    tenant_id=tenant_id,
                    site_id=site_id,
                    assigned_engineer_id=survey_engineer_id,
                    status="Scheduled",
                ),
                Survey(
                    tenant_id=tenant_id,
                    site_id=site_id,
                    assigned_engineer_id=other_survey_engineer_id,
                    status="Submitted",
                ),
            ])

            session.add_all([
                Lead(
                    tenant_id=tenant_id,
                    reference=f"LEAD-{tenant_id.hex[:8]}",
                    customer_name="Tenant Sales Lead",
                    location="Bengaluru",
                    customer_type="Residential",
                    lead_source="Website",
                    requirement_summary="Solar installation",
                    owner_user_id=sales_user_id,
                    status="New",
                ),
                Lead(
                    tenant_id=other_tenant_id,
                    reference=f"LEAD-{other_tenant_id.hex[:8]}",
                    customer_name="Other Tenant Lead",
                    location="Mysuru",
                    customer_type="Residential",
                    lead_source="Website",
                    requirement_summary="Solar installation",
                    owner_user_id=other_sales_user_id,
                    status="New",
                ),
            ])
            session.add_all([
                Material(
                    id=material_id,
                    tenant_id=tenant_id,
                    sku=f"MAT-{tenant_id.hex[:8]}",
                    name="Dashboard Test Panel",
                    category="Solar Panel",
                    unit_of_measure="piece",
                    is_active=True,
                ),
                Material(
                    id=other_material_id,
                    tenant_id=other_tenant_id,
                    sku=f"MAT-{other_tenant_id.hex[:8]}",
                    name="Other Tenant Panel",
                    category="Solar Panel",
                    unit_of_measure="piece",
                    is_active=True,
                ),
                Warehouse(
                    id=warehouse_id,
                    tenant_id=tenant_id,
                    name=f"Dashboard Warehouse {tenant_id.hex[:6]}",
                ),
                Warehouse(
                    id=other_warehouse_id,
                    tenant_id=other_tenant_id,
                    name=f"Other Warehouse {other_tenant_id.hex[:6]}",
                ),
            ])
            await session.flush()

            session.add_all([
                StockBalance(
                    tenant_id=tenant_id,
                    material_id=material_id,
                    warehouse_id=warehouse_id,
                    quantity_on_hand=Decimal(12),
                    quantity_allocated=Decimal(3),
                ),
                StockBalance(
                    tenant_id=other_tenant_id,
                    material_id=other_material_id,
                    warehouse_id=other_warehouse_id,
                    quantity_on_hand=Decimal(100),
                    quantity_allocated=Decimal(50),
                ),
            ])

            manager_project = Project(
                tenant_id=tenant_id,
                customer_id=customer_id,
                project_manager_id=manager_id,
                project_number=f"PRJ-{tenant_id.hex[:8]}-01",
                name="Assigned Manager Project",
                status="In Progress",
            )
            other_manager_project = Project(
                tenant_id=tenant_id,
                customer_id=customer_id,
                project_manager_id=other_manager_id,
                project_number=f"PRJ-{tenant_id.hex[:8]}-02",
                name="Other Manager Project",
                status="Planning",
            )
            session.add_all([manager_project, other_manager_project])
            await session.flush()

            assigned_milestone = Milestone(
                tenant_id=tenant_id,
                project_id=manager_project.id,
                name="Design milestone",
                sequence=1,
                status="In Progress",
            )
            other_milestone = Milestone(
                tenant_id=tenant_id,
                project_id=other_manager_project.id,
                name="Other design milestone",
                sequence=1,
                status="Pending",
            )
            session.add_all([assigned_milestone, other_milestone])
            await session.flush()

            session.add_all([
                ProjectTask(
                    tenant_id=tenant_id,
                    project_id=manager_project.id,
                    milestone_id=assigned_milestone.id,
                    assigned_to_user_id=engineer_id,
                    title="Assigned design task",
                    status="In Progress",
                ),
                ProjectTask(
                    tenant_id=tenant_id,
                    project_id=other_manager_project.id,
                    milestone_id=other_milestone.id,
                    assigned_to_user_id=other_engineer_id,
                    title="Other engineer task",
                    status="Pending",
                ),
            ])

            today = date.today()
            session.add_all([
                EquipmentAsset(
                    tenant_id=tenant_id,
                    project_id=manager_project.id,
                    serial_number=f"WARRANTY-EXPIRED-{tenant_id.hex[:8]}",
                    warranty_end_date=today - timedelta(days=1),
                ),
                EquipmentAsset(
                    tenant_id=tenant_id,
                    project_id=manager_project.id,
                    serial_number=f"WARRANTY-SOON-{tenant_id.hex[:8]}",
                    warranty_end_date=today + timedelta(days=10),
                ),
                EquipmentAsset(
                    tenant_id=tenant_id,
                    project_id=other_manager_project.id,
                    serial_number=f"WARRANTY-LATER-{tenant_id.hex[:8]}",
                    warranty_end_date=today + timedelta(days=60),
                ),
                EquipmentAsset(
                    tenant_id=tenant_id,
                    project_id=manager_project.id,
                    serial_number=f"WARRANTY-BOUNDARY-{tenant_id.hex[:8]}",
                    warranty_end_date=today + timedelta(days=30),
                ),
                EquipmentAsset(
                    tenant_id=other_tenant_id,
                    project_id=manager_project.id,
                    serial_number=f"WARRANTY-OTHER-TENANT-{other_tenant_id.hex[:8]}",
                    warranty_end_date=today + timedelta(days=5),
                ),
            ])
            await session.commit()

    asyncio.run(create_records())

    yield {
        "tenant_id": tenant_id,
        "other_tenant_id": other_tenant_id,
        "customer_id": customer_id,
        "other_customer_id": other_customer_id,
        "sales_user_id": sales_user_id,
        "sales_sub": sales_sub,
        "manager_id": manager_id,
        "manager_sub": manager_sub,
        "engineer_id": engineer_id,
        "engineer_sub": engineer_sub,
        "survey_engineer_id": survey_engineer_id,
        "survey_engineer_sub": survey_engineer_sub,
        "material_id": material_id,
    }

    async def cleanup():
        async with dashboard_database_sessions() as session:
            tenant_ids = [tenant_id, other_tenant_id]

            await session.execute(
                delete(Survey).where(Survey.tenant_id.in_(tenant_ids))
            )
            await session.execute(
                delete(Site).where(Site.tenant_id.in_(tenant_ids))
            )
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
                delete(StockBalance).where(
                    StockBalance.tenant_id.in_(tenant_ids)
                )
            )
            await session.execute(
                delete(Material).where(Material.tenant_id.in_(tenant_ids))
            )
            await session.execute(
                delete(Warehouse).where(Warehouse.tenant_id.in_(tenant_ids))
            )
            await session.execute(
                delete(EquipmentAsset).where(
                    EquipmentAsset.tenant_id.in_(tenant_ids)
                )
            )
            await session.execute(
                delete(Project).where(Project.tenant_id.in_(tenant_ids))
            )
            await session.execute(
                delete(Lead).where(Lead.tenant_id.in_(tenant_ids))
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
def dashboard_client(dashboard_context):
    original_overrides = app.dependency_overrides.copy()

    def allow_dashboard_access(request: Request):
        request.state.tenant_id = str(dashboard_context["tenant_id"])
        return {
            "id": "dashboard-test-user",
            "db_user_id": str(uuid4()),
            "tenant_id": str(dashboard_context["tenant_id"]),
            "role": "tenant_admin",
        }

    app.dependency_overrides[get_current_user] = allow_dashboard_access

    with TestClient(app) as client:
        yield client

    app.dependency_overrides.clear()
    app.dependency_overrides.update(original_overrides)


def test_tenant_admin_dashboard_returns_overview(
    dashboard_client,
    dashboard_context,
):
    response = dashboard_client.get("/api/v1/dashboard")

    assert response.status_code == 200, response.text

    result = response.json()

    assert result["role"] == "tenant_admin"

    metrics = {
        metric["key"]: metric["value"]
        for metric in result["metrics"]
    }

    assert metrics["customers"] == 1
    assert metrics["leads"] == 1
    assert metrics["projects"] == 2
    assert metrics["proposals"] == 0
    assert metrics["surveys"] == 2
    assert metrics["active_materials"] == 1

    warranty = result["warranty_alerts"]
    assert warranty["expired_count"] == 1
    assert warranty["expiring_count"] == 2
    assert len(warranty["alerts"]) == 3
    assert {item["status"] for item in warranty["alerts"]} == {
        "expired",
        "expiring",
    }
    serials = {item["serial_number"] for item in warranty["alerts"]}
    assert any("WARRANTY-BOUNDARY" in serial for serial in serials)
    assert all("WARRANTY-LATER" not in serial for serial in serials)
    assert all("WARRANTY-OTHER-TENANT" not in serial for serial in serials)


@pytest.fixture
def sales_dashboard_client(dashboard_context):
    original_overrides = app.dependency_overrides.copy()

    def allow_sales_access(request: Request):
        request.state.tenant_id = str(dashboard_context["tenant_id"])
        return {
            "id": dashboard_context["sales_sub"],
            "db_user_id": str(dashboard_context["sales_user_id"]),
            "tenant_id": str(dashboard_context["tenant_id"]),
            "role": "sales",
        }

    app.dependency_overrides[get_current_user] = allow_sales_access

    with TestClient(app) as client:
        yield client

    app.dependency_overrides.clear()
    app.dependency_overrides.update(original_overrides)


def test_sales_dashboard_counts_tenant_wide_leads_only(
    sales_dashboard_client,
):
    response = sales_dashboard_client.get("/api/v1/dashboard")

    assert response.status_code == 200, response.text

    result = response.json()

    assert result["role"] == "sales"
    assert result["lead_statuses"] == {"New": 1}

    metrics = {
        metric["key"]: metric["value"]
        for metric in result["metrics"]
    }
    assert metrics["leads"] == 1


@pytest.fixture
def project_manager_dashboard_client(dashboard_context):
    original_overrides = app.dependency_overrides.copy()

    def allow_project_manager_access(request: Request):
        request.state.tenant_id = str(dashboard_context["tenant_id"])
        return {
            "id": dashboard_context["manager_sub"],
            "db_user_id": str(dashboard_context["manager_id"]),
            "tenant_id": str(dashboard_context["tenant_id"]),
            "role": "project_manager",
        }

    app.dependency_overrides[get_current_user] = allow_project_manager_access

    with TestClient(app) as client:
        yield client

    app.dependency_overrides.clear()
    app.dependency_overrides.update(original_overrides)


def test_project_manager_dashboard_shows_only_assigned_projects(
    project_manager_dashboard_client,
):
    response = project_manager_dashboard_client.get("/api/v1/dashboard")

    assert response.status_code == 200, response.text

    result = response.json()

    assert result["role"] == "project_manager"

    metrics = {
        metric["key"]: metric["value"]
        for metric in result["metrics"]
    }

    assert metrics["projects"] == 1
    assert result["project_statuses"] == {"In Progress": 1}


@pytest.fixture
def procurement_dashboard_client(dashboard_context):
    original_overrides = app.dependency_overrides.copy()

    def allow_procurement_access(request: Request):
        request.state.tenant_id = str(dashboard_context["tenant_id"])
        return {
            "id": "dashboard-procurement-user",
            "db_user_id": str(uuid4()),
            "tenant_id": str(dashboard_context["tenant_id"]),
            "role": "procurement",
        }

    app.dependency_overrides[get_current_user] = allow_procurement_access

    with TestClient(app) as client:
        yield client

    app.dependency_overrides.clear()
    app.dependency_overrides.update(original_overrides)


def test_procurement_dashboard_aggregates_tenant_stock_only(
    procurement_dashboard_client,
):
    response = procurement_dashboard_client.get("/api/v1/dashboard")

    assert response.status_code == 200, response.text

    result = response.json()

    assert result["role"] == "procurement"

    metrics = {
        metric["key"]: metric["value"]
        for metric in result["metrics"]
    }

    assert metrics["active_materials"] == 1
    assert Decimal(metrics["stock_on_hand"]) == Decimal("12.000")
    assert Decimal(metrics["stock_allocated"]) == Decimal("3.000")


@pytest.fixture
def design_engineer_dashboard_client(dashboard_context):
    original_overrides = app.dependency_overrides.copy()

    def allow_engineer_access(request: Request):
        request.state.tenant_id = str(dashboard_context["tenant_id"])
        return {
            "id": dashboard_context["engineer_sub"],
            "db_user_id": str(dashboard_context["engineer_id"]),
            "tenant_id": str(dashboard_context["tenant_id"]),
            "role": "design_engineer",
        }

    app.dependency_overrides[get_current_user] = allow_engineer_access

    with TestClient(app) as client:
        yield client

    app.dependency_overrides.clear()
    app.dependency_overrides.update(original_overrides)


def test_design_engineer_dashboard_shows_only_assigned_tasks(
    design_engineer_dashboard_client,
):
    response = design_engineer_dashboard_client.get("/api/v1/dashboard")

    assert response.status_code == 200, response.text

    result = response.json()

    assert result["role"] == "design_engineer"
    assert result["task_statuses"] == {"In Progress": 1}

    metrics = {
        metric["key"]: metric["value"]
        for metric in result["metrics"]
    }
    assert metrics["assigned_tasks"] == 1


@pytest.fixture
def survey_engineer_dashboard_client(dashboard_context):
    original_overrides = app.dependency_overrides.copy()

    def allow_survey_engineer_access(request: Request):
        request.state.tenant_id = str(dashboard_context["tenant_id"])
        return {
            "id": dashboard_context["survey_engineer_sub"],
            "db_user_id": str(dashboard_context["survey_engineer_id"]),
            "tenant_id": str(dashboard_context["tenant_id"]),
            "role": "survey_engineer",
        }

    app.dependency_overrides[get_current_user] = (
        allow_survey_engineer_access
    )

    with TestClient(app) as client:
        yield client

    app.dependency_overrides.clear()
    app.dependency_overrides.update(original_overrides)


def test_survey_engineer_dashboard_shows_only_assigned_surveys(
    survey_engineer_dashboard_client,
):
    response = survey_engineer_dashboard_client.get("/api/v1/dashboard")

    assert response.status_code == 200, response.text

    result = response.json()

    assert result["role"] == "survey_engineer"
    assert result["survey_statuses"] == {"Scheduled": 1}

    metrics = {
        metric["key"]: metric["value"]
        for metric in result["metrics"]
    }
    assert metrics["assigned_surveys"] == 1

def test_global_search_returns_leads_and_materials_for_sales(
    sales_dashboard_client,
):
    response = sales_dashboard_client.get(
        "/api/v1/search",
        params={"q": "Solar"},
    )

    assert response.status_code == 200, response.text
    result_types = {
        item["type"] for item in response.json()["results"]
    }

    assert "lead" in result_types
    assert "material" in result_types


def test_global_search_excludes_other_tenant_records(
    sales_dashboard_client,
):
    response = sales_dashboard_client.get(
        "/api/v1/search",
        params={"q": "Tenant"},
    )

    assert response.status_code == 200, response.text
    titles = [
        item["title"] for item in response.json()["results"]
    ]

    assert "Tenant Sales Lead" in titles
    assert "Other Tenant Lead" not in titles
    assert "Other Tenant Customer" not in titles


def test_global_search_respects_project_manager_role(
    dashboard_client,
    dashboard_context,
):
    original_user = app.dependency_overrides[get_current_user]

    def allow_manager_access(request: Request):
        request.state.tenant_id = str(dashboard_context["tenant_id"])
        return {
            "id": dashboard_context["manager_sub"],
            "db_user_id": str(dashboard_context["manager_id"]),
            "tenant_id": str(dashboard_context["tenant_id"]),
            "role": "project_manager",
        }

    app.dependency_overrides[get_current_user] = allow_manager_access

    try:
        response = dashboard_client.get(
            "/api/v1/search",
            params={"q": "Manager"},
        )
    finally:
        app.dependency_overrides[get_current_user] = original_user

    assert response.status_code == 200, response.text

    results = response.json()["results"]
    assert {item["type"] for item in results} == {"project"}

    titles = {item["title"] for item in results}
    assert "Assigned Manager Project" in titles
    assert "Other Manager Project" in titles


def test_global_search_rejects_short_query(dashboard_client):
    response = dashboard_client.get(
        "/api/v1/search",
        params={"q": " "},
    )

    assert response.status_code == 422



def test_csv_exports_support_all_six_resources(dashboard_client):
    resources = (
        "leads",
        "customers",
        "projects",
        "materials",
        "proposals",
        "surveys",
    )

    for resource in resources:
        response = dashboard_client.get(
            f"/api/v1/exports/{resource}"
        )

        assert response.status_code == 200, (
            f"{resource}: {response.status_code} {response.text}"
        )
        assert "text/csv" in response.headers["content-type"]
        assert f"solar360_{resource}.csv" in response.headers[
            "content-disposition"
        ]

        # Every export must contain a CSV header row.
        assert response.text.strip()


def test_lead_csv_export_applies_existing_filters(dashboard_client):
    response = dashboard_client.get(
        "/api/v1/exports/leads",
        params={"status": "New", "search": "Tenant"},
    )

    assert response.status_code == 200, response.text
    assert "Tenant Sales Lead" in response.text

    response = dashboard_client.get(
        "/api/v1/exports/leads",
        params={"status": "Qualified"},
    )

    assert response.status_code == 200, response.text
    assert "Tenant Sales Lead" not in response.text


def test_customer_csv_export_excludes_other_tenants(dashboard_client):
    response = dashboard_client.get("/api/v1/exports/customers")

    assert response.status_code == 200, response.text
    assert "Dashboard Test Customer" in response.text
    assert "Other Tenant Customer" not in response.text


def test_survey_engineer_csv_export_only_includes_assigned_surveys(
    dashboard_client,
    dashboard_context,
):
    original_user = app.dependency_overrides[get_current_user]

    def allow_survey_engineer_access(request: Request):
        request.state.tenant_id = str(dashboard_context["tenant_id"])
        return {
            "id": dashboard_context["survey_engineer_sub"],
            "db_user_id": str(dashboard_context["survey_engineer_id"]),
            "tenant_id": str(dashboard_context["tenant_id"]),
            "role": "survey_engineer",
        }

    app.dependency_overrides[get_current_user] = (
        allow_survey_engineer_access
    )

    try:
        response = dashboard_client.get("/api/v1/exports/surveys")
        forbidden = dashboard_client.get("/api/v1/exports/materials")
    finally:
        app.dependency_overrides[get_current_user] = original_user

    assert response.status_code == 200, response.text
    assert "Scheduled" in response.text
    assert "Submitted" not in response.text
    assert forbidden.status_code == 403


def test_project_manager_cannot_export_proposals(
    dashboard_client,
    dashboard_context,
):
    original_user = app.dependency_overrides[get_current_user]

    def allow_manager_access(request: Request):
        request.state.tenant_id = str(dashboard_context["tenant_id"])
        return {
            "id": dashboard_context["manager_sub"],
            "db_user_id": str(dashboard_context["manager_id"]),
            "tenant_id": str(dashboard_context["tenant_id"]),
            "role": "project_manager",
        }

    app.dependency_overrides[get_current_user] = allow_manager_access

    try:
        response = dashboard_client.get("/api/v1/exports/proposals")
    finally:
        app.dependency_overrides[get_current_user] = original_user

    assert response.status_code == 403


def test_csv_export_rejects_unknown_resource_and_invalid_date_range(
    dashboard_client,
):
    unknown = dashboard_client.get("/api/v1/exports/unknown")
    invalid_dates = dashboard_client.get(
        "/api/v1/exports/leads",
        params={
            "date_from": "2026-12-25",
            "date_to": "2026-01-01",
        },
    )

    assert unknown.status_code == 404
    assert invalid_dates.status_code == 400

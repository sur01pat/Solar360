import asyncio
from uuid import uuid4

import pytest
from fastapi import Request
from fastapi.testclient import TestClient
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.api import customers, leads
from app.core import database
from app.core.config import settings
from app.main import app
from app.models.customer import Customer
from app.models.lead import Lead, LeadActivity, LeadReferenceCounter
from app.models.site import Site
from app.models.tenant import Tenant
from app.models.user import User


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
    slug = f"lead-test-{uuid4().hex[:12]}"
    cognito_sub = f"lead-test-{uuid4()}"

    async def create_records():
        async with database_sessions() as session:
            session.add(
                Tenant(
                    id=tenant_id,
                    name="Lead API Test",
                    slug=slug,
                    status="active",
                    plan="starter",
                    settings={},
                )
            )
            await session.flush()

            user = User(
                tenant_id=tenant_id,
                cognito_sub=cognito_sub,
                email=f"lead-admin-{uuid4().hex[:8]}@example.com",
                role="tenant_admin",
                is_active=True,
            )
            session.add(user)
            await session.commit()
            await session.refresh(user)
            return user.id

    user_id = asyncio.run(create_records())

    yield {
        "tenant_id": tenant_id,
        "cognito_sub": cognito_sub,
        "user_id": user_id,
    }

    async def cleanup():
        async with database_sessions() as session:
            await session.execute(
                delete(LeadActivity).where(
                    LeadActivity.tenant_id == tenant_id
                )
            )
            await session.execute(
                delete(Site).where(Site.tenant_id == tenant_id)
            )
            await session.execute(
                delete(Lead).where(Lead.tenant_id == tenant_id)
            )
            await session.execute(
                delete(Customer).where(Customer.tenant_id == tenant_id)
            )
            await session.execute(
                delete(LeadReferenceCounter).where(
                    LeadReferenceCounter.tenant_id == tenant_id
                )
            )
            await session.execute(
                delete(User).where(User.tenant_id == tenant_id)
            )
            await session.execute(
                delete(Tenant).where(Tenant.id == tenant_id)
            )
            await session.commit()

    asyncio.run(cleanup())


@pytest.fixture
def client(tenant_context):
    original_overrides = app.dependency_overrides.copy()

    async def allow_lead_access(request: Request):
        request.state.tenant_id = str(tenant_context["tenant_id"])
        return {
            "id": tenant_context["cognito_sub"],
            "email": "lead-admin@example.com",
            "tenant_id": str(tenant_context["tenant_id"]),
            "role": "tenant_admin",
        }

    app.dependency_overrides[
        leads.read_dependency.dependency
    ] = allow_lead_access
    app.dependency_overrides[
        leads.write_dependency.dependency
    ] = allow_lead_access
    app.dependency_overrides[
        customers.read_dependency.dependency
    ] = allow_lead_access
    app.dependency_overrides[
        customers.write_dependency.dependency
    ] = allow_lead_access

    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(original_overrides)


def lead_payload(**overrides):
    payload = {
        "customer_name": "Test Solar Customer",
        "email": f"customer-{uuid4().hex[:8]}@example.com",
        "phone": "9876543210",
        "location": "Bengaluru",
        "customer_type": "Residential",
        "lead_source": "Website",
        "requirement_summary": "Residential rooftop solar installation",
    }
    payload.update(overrides)
    return payload


def test_create_lead(client):
    response = client.post(
        "/api/v1/leads/",
        json=lead_payload(),
    )

    assert response.status_code == 201
    data = response.json()
    assert data["reference"].startswith("LD-")
    assert len(data["reference"].split("-")[2]) == 5
    assert data["status"] == "New"


def test_duplicate_warning_returns_matching_lead(client):
    payload = lead_payload()
    created = client.post("/api/v1/leads/", json=payload)
    assert created.status_code == 201

    response = client.get(
        "/api/v1/leads/duplicates",
        params={"email": payload["email"]},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["has_duplicates"] is True
    assert data["matches"][0]["reference"] == created.json()["reference"]


def test_duplicate_does_not_block_lead_creation(client):
    payload = lead_payload()
    first = client.post("/api/v1/leads/", json=payload)
    second = client.post("/api/v1/leads/", json=payload)

    assert first.status_code == 201
    assert second.status_code == 201
    assert first.json()["id"] != second.json()["id"]


def test_valid_status_transitions(client):
    created = client.post(
        "/api/v1/leads/",
        json=lead_payload(),
    )
    lead_id = created.json()["id"]

    for next_status in (
        "Contacted",
        "Qualified",
        "Site Survey Scheduled",
        "Proposal Sent",
        "Won",
    ):
        response = client.patch(
            f"/api/v1/leads/{lead_id}/status",
            json={"status": next_status},
        )
        assert response.status_code == 200
        assert response.json()["status"] == next_status


def test_invalid_status_transition_is_blocked(client):
    created = client.post(
        "/api/v1/leads/",
        json=lead_payload(),
    )
    lead_id = created.json()["id"]

    response = client.patch(
        f"/api/v1/leads/{lead_id}/status",
        json={"status": "Qualified"},
    )

    assert response.status_code == 409


def test_activity_is_recorded_for_lead_changes(client):
    created = client.post(
        "/api/v1/leads/",
        json=lead_payload(),
    )
    lead_id = created.json()["id"]

    status_response = client.patch(
        f"/api/v1/leads/{lead_id}/status",
        json={"status": "Contacted"},
    )
    assert status_response.status_code == 200

    note_response = client.post(
        f"/api/v1/leads/{lead_id}/notes",
        json={"description": "Customer contacted by phone"},
    )
    assert note_response.status_code == 201

    response = client.get(
        f"/api/v1/leads/{lead_id}/activities"
    )

    assert response.status_code == 200
    activity_types = [
        item["activity_type"] for item in response.json()
    ]
    assert "created" in activity_types
    assert "status_changed" in activity_types
    assert "note" in activity_types


def test_cross_tenant_lead_access_is_blocked(client, database_sessions):
    other_tenant_id = uuid4()
    other_slug = f"other-lead-{uuid4().hex[:12]}"

    async def create_other_tenant():
        async with database_sessions() as session:
            session.add(
                Tenant(
                    id=other_tenant_id,
                    name="Other Lead Tenant",
                    slug=other_slug,
                    status="active",
                    plan="starter",
                    settings={},
                )
            )
            await session.flush()

            other_user = User(
                tenant_id=other_tenant_id,
                cognito_sub=f"other-{uuid4()}",
                email=f"other-{uuid4().hex[:8]}@example.com",
                role="sales",
                is_active=True,
            )
            session.add(other_user)
            await session.flush()

            lead = Lead(
                tenant_id=other_tenant_id,
                reference=f"LD-{2026}-99999",
                customer_name="Other Tenant Customer",
                location="Bengaluru",
                customer_type="Residential",
                lead_source="Website",
                requirement_summary="Other tenant lead",
                status="New",
                owner_user_id=other_user.id,
            )
            session.add(lead)
            await session.commit()
            await session.refresh(lead)
            return lead.id

    other_lead_id = asyncio.run(create_other_tenant())

    try:
        response = client.get(
            f"/api/v1/leads/{other_lead_id}"
        )
        assert response.status_code == 404
    finally:
        async def cleanup():
            async with database_sessions() as session:
                await session.execute(
                    delete(LeadActivity).where(
                        LeadActivity.tenant_id == other_tenant_id
                    )
                )
                await session.execute(
                    delete(Lead).where(
                        Lead.tenant_id == other_tenant_id
                    )
                )
                await session.execute(
                    delete(LeadReferenceCounter).where(
                        LeadReferenceCounter.tenant_id == other_tenant_id
                    )
                )
                await session.execute(
                    delete(User).where(
                        User.tenant_id == other_tenant_id
                    )
                )
                await session.execute(
                    delete(Tenant).where(
                        Tenant.id == other_tenant_id
                    )
                )
                await session.commit()

        asyncio.run(cleanup())

def create_qualified_lead(client):
    response = client.post(
        "/api/v1/leads/",
        json=lead_payload(),
    )
    assert response.status_code == 201
    lead_id = response.json()["id"]

    for next_status in ("Contacted", "Qualified"):
        response = client.patch(
            f"/api/v1/leads/{lead_id}/status",
            json={"status": next_status},
        )
        assert response.status_code == 200

    return lead_id


def conversion_payload(**overrides):
    payload = {
        "customer_name": "Test Solar Customer",
        "email": "converted@example.com",
        "phone": "9876543210",
        "billing_address": None,
        "site_address": "12, Example Road, Bengaluru",
        "latitude": 12.9716,
        "longitude": 77.5946,
    }
    payload.update(overrides)
    return payload


def test_convert_qualified_lead_creates_customer_and_site(client):
    lead_id = create_qualified_lead(client)

    response = client.post(
        f"/api/v1/leads/{lead_id}/convert",
        json=conversion_payload(),
    )

    assert response.status_code == 201
    data = response.json()
    assert data["customer"]["name"] == "Test Solar Customer"
    assert data["customer"]["billing_address"] is None
    assert data["site"]["address"] == "12, Example Road, Bengaluru"
    assert data["site"]["latitude"] == 12.9716
    assert data["site"]["longitude"] == 77.5946


def test_second_lead_conversion_returns_409(client):
    lead_id = create_qualified_lead(client)

    first = client.post(
        f"/api/v1/leads/{lead_id}/convert",
        json=conversion_payload(),
    )
    assert first.status_code == 201

    second = client.post(
        f"/api/v1/leads/{lead_id}/convert",
        json=conversion_payload(),
    )
    assert second.status_code == 409


def create_converted_customer(client):
    lead_id = create_qualified_lead(client)
    response = client.post(
        f"/api/v1/leads/{lead_id}/convert",
        json=conversion_payload(),
    )
    assert response.status_code == 201
    return response.json()["customer"]["id"]


def test_customer_list_and_detail_include_site_count(client):
    customer_id = create_converted_customer(client)

    response = client.get("/api/v1/customers/")
    assert response.status_code == 200

    customer = next(
        item for item in response.json()
        if item["id"] == customer_id
    )
    assert customer["site_count"] == 1

    detail = client.get(f"/api/v1/customers/{customer_id}")
    assert detail.status_code == 200
    assert detail.json()["name"] == "Test Solar Customer"
    assert len(detail.json()["sites"]) == 1


def test_customer_can_have_multiple_sites(client):
    customer_id = create_converted_customer(client)

    response = client.post(
        f"/api/v1/customers/{customer_id}/sites",
        json={
            "address": "45, Second Road, Bengaluru",
            "latitude": 12.9352,
            "longitude": 77.6245,
        },
    )

    assert response.status_code == 201
    assert response.json()["address"] == "45, Second Road, Bengaluru"

    detail = client.get(f"/api/v1/customers/{customer_id}")
    assert detail.status_code == 200
    assert len(detail.json()["sites"]) == 2

    listing = client.get("/api/v1/customers/")
    customer = next(
        item for item in listing.json()
        if item["id"] == customer_id
    )
    assert customer["site_count"] == 2

import asyncio
from uuid import uuid4

import pytest
from fastapi import Request
from fastapi.testclient import TestClient
from sqlalchemy import delete, select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.api import surveys
from app.core import database
from app.core.config import settings
from app.main import app
from app.models.customer import Customer
from app.models.site import Site
from app.models.survey import Survey, SurveyActivity, SurveyPhoto
from app.models.tenant import Tenant
from app.models.user import User
from app.core.security import get_current_user
from app.modules.surveys import survey_service
from app.core.database import AppSessionLocal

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

    app_sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    admin_sessions = async_sessionmaker(admin_engine, expire_on_commit=False)

    monkeypatch.setattr(database, "AppSessionLocal", app_sessions)

    yield admin_sessions

    asyncio.run(app_engine.dispose())
    asyncio.run(admin_engine.dispose())


@pytest.fixture
def survey_context(database_sessions):
    tenant_id = uuid4()
    customer_id = uuid4()
    site_id = uuid4()

    engineer_id = uuid4()
    manager_id = uuid4()
    admin_id = uuid4()

    engineer_sub = f"survey-engineer-{uuid4()}"
    manager_sub = f"project-manager-{uuid4()}"
    admin_sub = f"tenant-admin-{uuid4()}"

    async def create_records():
        async with database_sessions() as session:
            session.add(
                Tenant(
                    id=tenant_id,
                    name="Survey Test Tenant",
                    slug=f"survey-test-{tenant_id.hex[:12]}",
                    status="active",
                    plan="test",
                    settings={},
                )
            )
            await session.flush()

            session.add(
                Customer(
                    id=customer_id,
                    tenant_id=tenant_id,
                    name="Survey Test Customer",
                    email="survey-customer@example.com",
                    phone="9876543210",
                    billing_address=None,
                )
            )
            await session.flush()

            session.add(
                Site(
                    id=site_id,
                    tenant_id=tenant_id,
                    customer_id=customer_id,
                    address="Whitefield, Bengaluru",
                    latitude=12.9698,
                    longitude=77.7500,
                    attributes={},
                )
            )

            session.add_all(
                [
                    User(
                        id=engineer_id,
                        tenant_id=tenant_id,
                        cognito_sub=engineer_sub,
                        email="engineer@example.com",
                        role="survey_engineer",
                        is_active=True,
                    ),
                    User(
                        id=manager_id,
                        tenant_id=tenant_id,
                        cognito_sub=manager_sub,
                        email="manager@example.com",
                        role="project_manager",
                        is_active=True,
                    ),
                    User(
                        id=admin_id,
                        tenant_id=tenant_id,
                        cognito_sub=admin_sub,
                        email="admin@example.com",
                        role="tenant_admin",
                        is_active=True,
                    ),
                ]
            )
            await session.commit()

    asyncio.run(create_records())

    yield {
        "tenant_id": tenant_id,
        "site_id": site_id,
        "engineer_id": engineer_id,
        "manager_id": manager_id,
        "admin_id": admin_id,
        "engineer_sub": engineer_sub,
        "manager_sub": manager_sub,
        "admin_sub": admin_sub,
    }

    async def cleanup():
        async with database_sessions() as session:
            await session.execute(
                delete(SurveyActivity).where(
                    SurveyActivity.tenant_id == tenant_id
                )
            )
            await session.execute(
                delete(SurveyPhoto).where(
                    SurveyPhoto.tenant_id == tenant_id
                )
            )
            await session.execute(
                delete(Survey).where(Survey.tenant_id == tenant_id)
            )
            await session.execute(
                delete(Site).where(Site.tenant_id == tenant_id)
            )
            await session.execute(
                delete(Customer).where(Customer.tenant_id == tenant_id)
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
def survey_client(survey_context):
    original_overrides = app.dependency_overrides.copy()
    active_identity = {"role": "tenant_admin"}

    identities = {
        "survey_engineer": survey_context["engineer_sub"],
        "project_manager": survey_context["manager_sub"],
        "tenant_admin": survey_context["admin_sub"],
        "sales": survey_context["manager_sub"],
    }

    def allow_survey_access(request: Request):
        role = active_identity["role"]
        request.state.tenant_id = str(survey_context["tenant_id"])
        return {
            "id": identities[role],
            "tenant_id": str(survey_context["tenant_id"]),
            "role": role,
        }

    app.dependency_overrides[get_current_user] = allow_survey_access

    with TestClient(app) as test_client:
        yield test_client, active_identity

    app.dependency_overrides.clear()
    app.dependency_overrides.update(original_overrides)


def test_create_survey_as_project_manager(survey_client, survey_context):
    client, identity = survey_client
    identity["role"] = "project_manager"

    response = client.post(
        "/api/v1/surveys/",
        json={
            "site_id": str(survey_context["site_id"]),
            "assigned_engineer_id": str(survey_context["engineer_id"]),
        },
    )

    assert response.status_code == 201, response.text
    survey = response.json()
    assert survey["status"] == "Scheduled"
    assert survey["assigned_engineer_id"] == str(
        survey_context["engineer_id"]
    )
    assert survey["customer_name"] == "Survey Test Customer"
    assert survey["site_address"] == "Whitefield, Bengaluru"
    assert survey["site_latitude"] == pytest.approx(12.9698)
    assert survey["site_longitude"] == pytest.approx(77.7500)

def test_assigned_survey_engineer_can_view_survey(
    survey_client, survey_context
):
    client, identity = survey_client

    identity["role"] = "project_manager"

    create_response = client.post(
        "/api/v1/surveys/",
        json={
            "site_id": str(survey_context["site_id"]),
            "assigned_engineer_id": str(survey_context["engineer_id"]),
        },
    )

    assert create_response.status_code == 201, create_response.text
    survey_id = create_response.json()["id"]

    identity["role"] = "survey_engineer"

    response = client.get(f"/api/v1/surveys/{survey_id}")

    assert response.status_code == 200, response.text
    assert response.json()["id"] == survey_id
    assert response.json()["assigned_engineer_id"] == str(
        survey_context["engineer_id"]
    )

def test_sales_user_cannot_view_survey(survey_client, survey_context):
    client, identity = survey_client

    identity["role"] = "project_manager"

    create_response = client.post(
        "/api/v1/surveys/",
        json={
            "site_id": str(survey_context["site_id"]),
            "assigned_engineer_id": str(survey_context["engineer_id"]),
        },
    )

    assert create_response.status_code == 201, create_response.text
    survey_id = create_response.json()["id"]

    identity["role"] = "sales"

    response = client.get(f"/api/v1/surveys/{survey_id}")

    assert response.status_code == 403

def test_complete_survey_lifecycle(survey_client, survey_context):
    client, identity = survey_client

    # Project Manager schedules the survey.
    identity["role"] = "project_manager"

    create_response = client.post(
        "/api/v1/surveys/",
        json={
            "site_id": str(survey_context["site_id"]),
            "assigned_engineer_id": str(survey_context["engineer_id"]),
        },
    )
    assert create_response.status_code == 201, create_response.text

    survey_id = create_response.json()["id"]
    assert create_response.json()["status"] == "Scheduled"

    # Survey Engineer completes the draft.
    identity["role"] = "survey_engineer"

    draft_response = client.patch(
        f"/api/v1/surveys/{survey_id}",
        json={
            "roof_type": "RCC",
            "usable_area": "1200.00",
            "gps_latitude": 12.9716,
            "gps_longitude": 77.5946,
            "gps_accuracy_meters": 8.5,
            "notes": "Initial site survey",
        },
    )
    assert draft_response.status_code == 200, draft_response.text
    assert draft_response.json()["status"] == "Draft"

    # Engineer submits the survey.
    response = client.post(f"/api/v1/surveys/{survey_id}/submit")
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "Submitted"

    # Project Manager returns it for clarification.
    identity["role"] = "project_manager"

    response = client.post(
        f"/api/v1/surveys/{survey_id}/return",
        json={"comments": "Please clarify the roof measurements."},
    )
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "Returned for Clarification"

    # Engineer updates and resubmits.
    identity["role"] = "survey_engineer"

    response = client.patch(
        f"/api/v1/surveys/{survey_id}",
        json={"dimensions": "40m x 30m"},
    )
    assert response.status_code == 200, response.text

    response = client.post(f"/api/v1/surveys/{survey_id}/submit")
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "Submitted"

    # Project Manager approves.
    identity["role"] = "project_manager"

    response = client.post(f"/api/v1/surveys/{survey_id}/approve")
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "Approved"

def test_survey_photo_upload_url(
    survey_client, survey_context, monkeypatch
):
    client, identity = survey_client
    identity["role"] = "project_manager"

    create_response = client.post(
        "/api/v1/surveys/",
        json={
            "site_id": str(survey_context["site_id"]),
            "assigned_engineer_id": str(survey_context["engineer_id"]),
        },
    )
    assert create_response.status_code == 201, create_response.text
    survey_id = create_response.json()["id"]

    captured = {}

    class FakeS3Client:
        def generate_presigned_url(
            self, operation, Params, ExpiresIn
        ):
            captured["operation"] = operation
            captured["params"] = Params
            captured["expires_in"] = ExpiresIn
            return "https://example.com/presigned-upload"

    monkeypatch.setattr(
        survey_service.boto3,
        "client",
        lambda *args, **kwargs: FakeS3Client(),
    )

    identity["role"] = "survey_engineer"

    response = client.post(
        f"/api/v1/surveys/{survey_id}/photos/upload-url",
        json={
            "file_name": "roof photo.jpg",
            "content_type": "image/jpeg",
        },
    )

    assert response.status_code == 200, response.text
    result = response.json()

    assert result["upload_url"] == "https://example.com/presigned-upload"
    assert result["s3_key"].startswith(
        f"tenants/{survey_context['tenant_id']}/surveys/{survey_id}/photos/"
    )
    assert result["s3_key"].endswith("roof_photo.jpg")
    assert captured["operation"] == "put_object"
    assert captured["params"]["ContentType"] == "image/jpeg"

def test_register_survey_photo(
    survey_client, survey_context, monkeypatch
):
    client, identity = survey_client
    identity["role"] = "project_manager"

    create_response = client.post(
        "/api/v1/surveys/",
        json={
            "site_id": str(survey_context["site_id"]),
            "assigned_engineer_id": str(survey_context["engineer_id"]),
        },
    )
    assert create_response.status_code == 201, create_response.text
    survey_id = create_response.json()["id"]

    s3_key = (
        f"tenants/{survey_context['tenant_id']}/surveys/"
        f"{survey_id}/photos/test-photo/roof.jpg"
    )

    class FakeS3Client:
        def head_object(self, Bucket, Key):
            assert Bucket == settings.s3_bucket_name
            assert Key == s3_key
            return {
                "ContentLength": 102400,
                "ContentType": "image/jpeg",
            }

    monkeypatch.setattr(
        survey_service.boto3,
        "client",
        lambda *args, **kwargs: FakeS3Client(),
    )

    identity["role"] = "survey_engineer"

    response = client.post(
        f"/api/v1/surveys/{survey_id}/photos",
        json={
            "s3_key": s3_key,
            "file_name": "roof.jpg",
            "content_type": "image/jpeg",
            "file_size_bytes": 102400,
        },
    )

    assert response.status_code == 201, response.text
    photo = response.json()
    assert photo["file_name"] == "roof.jpg"
    assert photo["content_type"] == "image/jpeg"
    assert photo["file_size_bytes"] == 102400

def test_approved_survey_rejects_photo_registration(
    survey_client, survey_context, monkeypatch
):
    client, identity = survey_client
    identity["role"] = "project_manager"

    create_response = client.post(
        "/api/v1/surveys/",
        json={
            "site_id": str(survey_context["site_id"]),
            "assigned_engineer_id": str(survey_context["engineer_id"]),
        },
    )
    assert create_response.status_code == 201, create_response.text
    survey_id = create_response.json()["id"]

    identity["role"] = "survey_engineer"

    response = client.patch(
        f"/api/v1/surveys/{survey_id}",
        json={"roof_type": "RCC"},
    )
    assert response.status_code == 200, response.text

    response = client.post(f"/api/v1/surveys/{survey_id}/submit")
    assert response.status_code == 200, response.text

    identity["role"] = "project_manager"
    response = client.post(f"/api/v1/surveys/{survey_id}/approve")
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "Approved"

    identity["role"] = "survey_engineer"

    s3_key = (
        f"tenants/{survey_context['tenant_id']}/surveys/"
        f"{survey_id}/photos/test-photo/roof.jpg"
    )

    class FakeS3Client:
        def head_object(self, **kwargs):
            raise AssertionError("S3 must not be called for an approved survey")

    monkeypatch.setattr(
        survey_service.boto3,
        "client",
        lambda *args, **kwargs: FakeS3Client(),
    )

    response = client.post(
        f"/api/v1/surveys/{survey_id}/photos",
        json={
            "s3_key": s3_key,
            "file_name": "roof.jpg",
            "content_type": "image/jpeg",
            "file_size_bytes": 102400,
        },
    )

    assert response.status_code == 409, response.text

def test_survey_rls_blocks_other_tenant(
    survey_client,
    survey_context,
):
    client, active_identity = survey_client
    active_identity["role"] = "project_manager"

    response = client.post(
        "/api/v1/surveys/",
        json={
            "site_id": str(survey_context["site_id"]),
            "assigned_engineer_id": str(survey_context["engineer_id"]),
        },
    )

    assert response.status_code == 201
    survey_id = response.json()["id"]

    async def run():
        async with database.AppSessionLocal() as session:
            other_tenant_id = str(uuid4())

            await session.execute(
                text(
                    "SELECT set_config("
                    "'app.current_tenant_id', :tenant_id, true)"
                ),
                {"tenant_id": other_tenant_id},
            )

            result = await session.execute(
                select(Survey).where(Survey.id == survey_id)
            )

            assert result.scalar_one_or_none() is None

    asyncio.run(run())

def test_survey_draft_updates_record_field_changes(
    survey_client,
    survey_context,
):
    client, active_identity = survey_client
    active_identity["role"] = "project_manager"

    response = client.post(
        "/api/v1/surveys/",
        json={
            "site_id": str(survey_context["site_id"]),
            "assigned_engineer_id": str(survey_context["engineer_id"]),
        },
    )
    assert response.status_code == 201
    survey_id = response.json()["id"]

    active_identity["role"] = "survey_engineer"

    response = client.patch(
        f"/api/v1/surveys/{survey_id}",
        json={
            "roof_type": "Flat",
            "orientation": "South",
        },
    )
    assert response.status_code == 200

    async def run():
        async with database.AppSessionLocal() as session:
            await session.execute(
                text(
                    "SELECT set_config("
                    "'app.current_tenant_id', :tenant_id, true)"
                ),
                {"tenant_id": str(survey_context["tenant_id"])},
            )

            result = await session.execute(
                select(SurveyActivity).where(
                    SurveyActivity.survey_id == survey_id,
                    SurveyActivity.activity_type == "draft_updated",
                    SurveyActivity.description.like("Survey fields updated:%"),
                )
            )
            activities = result.scalars().all()
            assert activities
            activity = activities[-1]

            assert "roof_type" in activity.description
            assert "None -> 'Flat'" in activity.description
            assert "orientation" in activity.description
            assert "None -> 'South'" in activity.description

    asyncio.run(run())

def test_survey_photo_view_url_checks_access_and_ownership(
    survey_client, survey_context, monkeypatch
):
    client, identity = survey_client
    identity["role"] = "project_manager"

    create_response = client.post(
        "/api/v1/surveys/",
        json={
            "site_id": str(survey_context["site_id"]),
            "assigned_engineer_id": str(survey_context["engineer_id"]),
        },
    )
    assert create_response.status_code == 201, create_response.text
    survey_id = create_response.json()["id"]

    s3_key = (
        f"tenants/{survey_context['tenant_id']}/surveys/"
        f"{survey_id}/photos/test-photo/roof.jpg"
    )

    class FakeS3Client:
        def head_object(self, Bucket, Key):
            return {
                "ContentLength": 102400,
                "ContentType": "image/jpeg",
            }

        def generate_presigned_url(self, operation, Params, ExpiresIn):
            assert operation == "get_object"
            assert Params["Bucket"] == settings.s3_bucket_name
            assert Params["Key"] == s3_key
            assert ExpiresIn == 900
            return "https://example.com/presigned-view"

    monkeypatch.setattr(
        survey_service.boto3,
        "client",
        lambda *args, **kwargs: FakeS3Client(),
    )

    identity["role"] = "survey_engineer"

    register_response = client.post(
        f"/api/v1/surveys/{survey_id}/photos",
        json={
            "s3_key": s3_key,
            "file_name": "roof.jpg",
            "content_type": "image/jpeg",
            "file_size_bytes": 102400,
        },
    )
    assert register_response.status_code == 201, register_response.text
    photo_id = register_response.json()["id"]

    view_response = client.get(
        f"/api/v1/surveys/{survey_id}/photos/{photo_id}/view-url"
    )
    assert view_response.status_code == 200, view_response.text
    assert view_response.json() == {
        "view_url": "https://example.com/presigned-view",
        "expires_in": 900,
    }

    # A photo ID not belonging to this survey must not be accessible.
    wrong_photo_response = client.get(
        f"/api/v1/surveys/{survey_id}/photos/{uuid4()}/view-url"
    )
    assert wrong_photo_response.status_code == 404, wrong_photo_response.text

    # A user without survey access must not obtain a viewing URL.
    identity["role"] = "sales"
    forbidden_response = client.get(
        f"/api/v1/surveys/{survey_id}/photos/{photo_id}/view-url"
    )
    assert forbidden_response.status_code == 403, forbidden_response.text



def test_project_manager_can_list_survey_sites(
    survey_client, survey_context
):
    client, identity = survey_client
    identity["role"] = "project_manager"

    response = client.get("/api/v1/surveys/lookup/sites")

    assert response.status_code == 200, response.text
    sites = response.json()

    assert len(sites) == 1
    assert sites[0]["id"] == str(survey_context["site_id"])
    assert sites[0]["customer_name"] == "Survey Test Customer"
    assert sites[0]["address"] == "Whitefield, Bengaluru"


def test_project_manager_can_list_active_survey_engineers(
    survey_client, survey_context
):
    client, identity = survey_client
    identity["role"] = "project_manager"

    response = client.get("/api/v1/surveys/lookup/engineers")

    assert response.status_code == 200, response.text
    engineers = response.json()

    assert len(engineers) == 1
    assert engineers[0]["id"] == str(survey_context["engineer_id"])
    assert engineers[0]["email"] == "engineer@example.com"


def test_survey_engineer_cannot_access_scheduling_lookups(
    survey_client,
):
    client, identity = survey_client
    identity["role"] = "survey_engineer"

    sites_response = client.get("/api/v1/surveys/lookup/sites")
    engineers_response = client.get(
        "/api/v1/surveys/lookup/engineers"
    )

    assert sites_response.status_code == 403
    assert engineers_response.status_code == 403
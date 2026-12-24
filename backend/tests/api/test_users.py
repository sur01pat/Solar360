
import asyncio
from uuid import uuid4

import pytest
from fastapi import HTTPException, Request
from fastapi.testclient import TestClient
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.api import users
from app.core import database
from app.core.config import settings
from app.main import app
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
    slug = f"user-test-{uuid4().hex[:12]}"

    async def create_tenant():
        async with database_sessions() as session:
            session.add(
                Tenant(
                    id=tenant_id,
                    name="User API Test",
                    slug=slug,
                    status="active",
                    plan="starter",
                    settings={},
                )
            )
            await session.commit()

    asyncio.run(create_tenant())

    yield {
        "tenant_id": tenant_id,
        "slug": slug,
    }

    async def cleanup():
        async with database_sessions() as session:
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

    async def allow_tenant_admin(request: Request):
        request.state.tenant_id = str(tenant_context["tenant_id"])
        return {
            "id": "test-tenant-admin",
            "email": "admin@example.com",
            "tenant_id": str(tenant_context["tenant_id"]),
            "role": "tenant_admin",
        }

    app.dependency_overrides[
        users.tenant_admin_dependency.dependency
    ] = allow_tenant_admin

    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(original_overrides)


async def create_user(
    database_sessions,
    tenant_id,
    email,
    role="sales",
):
    user = User(
        tenant_id=tenant_id,
        cognito_sub=f"test-{uuid4()}",
        email=email,
        role=role,
        is_active=True,
    )

    async with database_sessions() as session:
        session.add(user)
        await session.commit()
        await session.refresh(user)

    return user


def test_invite_user(client, tenant_context, monkeypatch):
    async def fake_invitation(**kwargs):
        return {
            "cognito_sub": f"test-{uuid4()}",
            "email": kwargs["email"],
            "role": kwargs["role"],
            "invitation_sent": True,
        }

    monkeypatch.setattr(
        users,
        "invite_cognito_user",
        fake_invitation,
    )

    response = client.post(
        "/api/v1/users/",
        json={
            "email": "newuser@example.com",
            "role": "sales",
        },
    )

    assert response.status_code == 201
    assert response.json()["email"] == "newuser@example.com"
    assert response.json()["role"] == "sales"
    assert response.json()["is_active"] is True


def test_duplicate_email_returns_conflict(
    client,
    database_sessions,
    tenant_context,
):
    email = f"duplicate-{uuid4().hex[:8]}@example.com"

    asyncio.run(
        create_user(
            database_sessions,
            tenant_context["tenant_id"],
            email,
        )
    )

    response = client.post(
        "/api/v1/users/",
        json={
            "email": email,
            "role": "sales",
        },
    )

    assert response.status_code == 409


def test_list_users(client, database_sessions, tenant_context):
    email = f"list-{uuid4().hex[:8]}@example.com"

    asyncio.run(
        create_user(
            database_sessions,
            tenant_context["tenant_id"],
            email,
        )
    )

    response = client.get("/api/v1/users/")

    assert response.status_code == 200
    assert any(
        user["email"] == email
        for user in response.json()
    )


def test_update_user_role(
    client,
    database_sessions,
    tenant_context,
):
    user = asyncio.run(
        create_user(
            database_sessions,
            tenant_context["tenant_id"],
            f"role-{uuid4().hex[:8]}@example.com",
        )
    )

    response = client.patch(
        f"/api/v1/users/{user.id}/role",
        json={"role": "project_manager"},
    )

    assert response.status_code == 200
    assert response.json()["role"] == "project_manager"


def test_deactivate_user(
    client,
    database_sessions,
    tenant_context,
):
    user = asyncio.run(
        create_user(
            database_sessions,
            tenant_context["tenant_id"],
            f"deactivate-{uuid4().hex[:8]}@example.com",
        )
    )

    response = client.patch(
        f"/api/v1/users/{user.id}/status",
        params={"is_active": "false"},
    )

    assert response.status_code == 200
    assert response.json()["is_active"] is False


def test_cross_tenant_user_update_is_blocked(
    client,
    database_sessions,
):
    other_tenant_id = uuid4()
    other_slug = f"other-{uuid4().hex[:12]}"

    async def create_other_tenant_user():
        async with database_sessions() as session:
            session.add(
                Tenant(
                    id=other_tenant_id,
                    name="Other Tenant",
                    slug=other_slug,
                    status="active",
                    plan="starter",
                    settings={},
                )
            )
            await session.flush()

            user = User(
                tenant_id=other_tenant_id,
                cognito_sub=f"other-{uuid4()}",
                email=f"other-{uuid4().hex[:8]}@example.com",
                role="sales",
                is_active=True,
            )
            session.add(user)
            await session.commit()
            await session.refresh(user)
            return user.id

    other_user_id = asyncio.run(create_other_tenant_user())

    try:
        response = client.patch(
            f"/api/v1/users/{other_user_id}/role",
            json={"role": "technician"},
        )

        assert response.status_code == 404
    finally:
        async def cleanup_other_tenant():
            async with database_sessions() as session:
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

        asyncio.run(cleanup_other_tenant())


def test_platform_admin_cannot_access_user_management():
    original_overrides = app.dependency_overrides.copy()

    async def deny_tenant_admin():
        raise HTTPException(
            status_code=403,
            detail="You do not have permission",
        )

    app.dependency_overrides[
        users.tenant_admin_dependency.dependency
    ] = deny_tenant_admin

    try:
        with TestClient(app) as test_client:
            response = test_client.get("/api/v1/users/")

        assert response.status_code == 403
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(original_overrides)


def test_database_failure_cleans_up_new_cognito_user(
    client,
    monkeypatch,
):
    cleanup_calls = []

    async def fake_invitation(**kwargs):
        return {
            "cognito_sub": "new-cognito-sub",
            "email": kwargs["email"],
            "role": kwargs["role"],
            "invitation_sent": True,
            "cognito_created": True,
        }

    async def fake_cleanup(email):
        cleanup_calls.append(email)

    class FakeResult:
        def scalar_one_or_none(self):
            return None

    class FakeDatabaseSession:
        async def execute(self, statement):
            return FakeResult()

        def add(self, user):
            pass

        async def commit(self):
            raise RuntimeError("Simulated database failure")

        async def rollback(self):
            pass

    async def fake_get_db():
        yield FakeDatabaseSession()

    monkeypatch.setattr(
        users,
        "invite_cognito_user",
        fake_invitation,
    )
    monkeypatch.setattr(
        users,
        "delete_created_cognito_user",
        fake_cleanup,
    )

    original_overrides = app.dependency_overrides.copy()
    app.dependency_overrides[users.db_dependency.dependency] = fake_get_db

    try:
        response = client.post(
            "/api/v1/users/",
            json={
                "email": "rollback-test@example.com",
                "role": "sales",
            },
        )
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(original_overrides)

    assert response.status_code == 500
    assert cleanup_calls == ["rollback-test@example.com"]
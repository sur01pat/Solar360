import asyncio
import time
from types import SimpleNamespace
from uuid import UUID, uuid4

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import HTTPException

from app.core import security
from app.core.config import settings


@pytest.fixture
def rsa_key_pair():
    private_key = rsa.generate_private_key(
        public_exponent=65537,
        key_size=2048,
    )
    return private_key, private_key.public_key()


@pytest.fixture
def token_factory(rsa_key_pair):
    private_key, _ = rsa_key_pair

    def create_token(**overrides):
        now = int(time.time())

        claims = {
            "sub": str(uuid4()),
            "email": "test@example.com",
            "iss": settings.cognito_issuer,
            "aud": settings.cognito_client_id,
            "iat": now,
            "exp": now + 3600,
            "token_use": "id",
            "custom:tenant_id": str(uuid4()),
            "custom:role": "tenant_admin",
        }

        claims.update(overrides)

        return jwt.encode(
            claims,
            private_key,
            algorithm="RS256",
        )

    return create_token


def mock_jwks(monkeypatch, public_key):
    class FakeJWKClient:
        def get_signing_key_from_jwt(self, token):
            return SimpleNamespace(key=public_key)

    async def fake_get_jwks_client():
        return FakeJWKClient()

    monkeypatch.setattr(
        security,
        "get_jwks_client",
        fake_get_jwks_client,
    )


def test_valid_cognito_token_returns_claims(
    monkeypatch,
    rsa_key_pair,
    token_factory,
):
    _, public_key = rsa_key_pair
    mock_jwks(monkeypatch, public_key)

    token = token_factory()

    claims = asyncio.run(security.verify_cognito_token(token))

    assert claims["token_use"] == "id"
    assert claims["custom:role"] == "tenant_admin"
    assert claims["email"] == "test@example.com"


def test_expired_token_is_rejected(
    monkeypatch,
    rsa_key_pair,
    token_factory,
):
    _, public_key = rsa_key_pair
    mock_jwks(monkeypatch, public_key)

    token = token_factory(exp=int(time.time()) - 3600)

    with pytest.raises(HTTPException) as exc:
        asyncio.run(security.verify_cognito_token(token))

    assert exc.value.status_code == 401


def test_wrong_audience_is_rejected(
    monkeypatch,
    rsa_key_pair,
    token_factory,
):
    _, public_key = rsa_key_pair
    mock_jwks(monkeypatch, public_key)

    token = token_factory(aud="wrong-client-id")

    with pytest.raises(HTTPException) as exc:
        asyncio.run(security.verify_cognito_token(token))

    assert exc.value.status_code == 401


def test_access_token_is_rejected(
    monkeypatch,
    rsa_key_pair,
    token_factory,
):
    _, public_key = rsa_key_pair
    mock_jwks(monkeypatch, public_key)

    token = token_factory(token_use="access")

    with pytest.raises(HTTPException) as exc:
        asyncio.run(security.verify_cognito_token(token))

    assert exc.value.status_code == 401


def test_missing_tenant_claim_is_rejected(
    monkeypatch,
    rsa_key_pair,
    token_factory,
):
    _, public_key = rsa_key_pair
    mock_jwks(monkeypatch, public_key)

    token = token_factory(**{"custom:tenant_id": ""})

    with pytest.raises(HTTPException) as exc:
        asyncio.run(security.verify_cognito_token(token))

    assert exc.value.status_code == 401


def test_invalid_tenant_uuid_is_rejected(
    monkeypatch,
    rsa_key_pair,
    token_factory,
):
    _, public_key = rsa_key_pair
    mock_jwks(monkeypatch, public_key)

    token = token_factory(**{"custom:tenant_id": "invalid-uuid"})

    with pytest.raises(HTTPException) as exc:
        asyncio.run(security.verify_cognito_token(token))

    assert exc.value.status_code == 401


def test_wrong_role_is_rejected():
    role_checker = security.require_role("platform_admin")

    with pytest.raises(HTTPException) as exc:
        asyncio.run(
            role_checker({
                "id": "test-user",
                "email": "test@example.com",
                "tenant_id": str(uuid4()),
                "role": "tenant_admin",
            })
        )

    assert exc.value.status_code == 403


def test_allowed_role_is_accepted():
    role_checker = security.require_role("tenant_admin")

    user = {
        "id": "test-user",
        "email": "test@example.com",
        "tenant_id": str(uuid4()),
        "role": "tenant_admin",
    }

    result = asyncio.run(role_checker(user))

    assert result == user

def test_valid_jwt_returns_user_and_tenant_data(
    monkeypatch,
    rsa_key_pair,
    token_factory,
):
    from types import SimpleNamespace

    from fastapi.testclient import TestClient

    from app.main import app

    _, public_key = rsa_key_pair
    mock_jwks(monkeypatch, public_key)

    tenant_id = str(uuid4())
    user_id = str(uuid4())

    token = token_factory(
        sub=user_id,
        **{"custom:tenant_id": tenant_id},
    )

    tenant = {
        "id": tenant_id,
        "name": "Solar360 Test",
        "slug": "solar360-test",
        "status": "active",
        "plan": "starter",
        "logo_s3_key": None,
        "settings": {},
    }

    db_user = SimpleNamespace(
        id=UUID(user_id),
        cognito_sub=user_id,
        email="test@example.com",
        tenant_id=UUID(tenant_id),
        role="tenant_admin",
        is_active=True,
    )

    class FakeSession:
        def __init__(self):
            self.execute_count = 0

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def execute(self, statement, params=None):
            self.execute_count += 1

            if self.execute_count == 1:
                return SimpleNamespace()

            return SimpleNamespace(
                scalar_one_or_none=lambda: db_user
            )

    monkeypatch.setattr(
        security,
        "AppSessionLocal",
        FakeSession,
    )

    app.dependency_overrides[security.get_current_tenant] = (
        lambda: tenant
    )

    try:
        with TestClient(app) as client:
            response = client.get(
                "/api/auth/me",
                headers={"Authorization": f"Bearer {token}"},
            )
    finally:
        app.dependency_overrides.pop(
            security.get_current_tenant,
            None,
        )

    assert response.status_code == 200

    data = response.json()
    assert data["user"]["id"] == user_id
    assert data["user"]["tenant_id"] == tenant_id
    assert data["user"]["role"] == "tenant_admin"
    assert data["tenant"]["name"] == "Solar360 Test"

def test_deactivated_user_is_rejected(
    monkeypatch,
):
    from types import SimpleNamespace

    from fastapi import HTTPException, Request
    from fastapi.security import HTTPAuthorizationCredentials

    tenant_id = uuid4()
    user = SimpleNamespace(
        cognito_sub="test-user",
        email="test@example.com",
        tenant_id=tenant_id,
        role="tenant_admin",
        is_active=False,
    )

    async def fake_verify_token(token):
        return {
            "sub": "test-user",
            "custom:tenant_id": str(tenant_id),
        }

    class FakeSession:
        def __init__(self):
            self.execute_count = 0

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def execute(self, statement, params=None):
            self.execute_count += 1
            return SimpleNamespace(
                scalar_one_or_none=lambda: user
            )

    monkeypatch.setattr(
        security,
        "verify_cognito_token",
        fake_verify_token,
    )
    monkeypatch.setattr(
        security,
        "AppSessionLocal",
        FakeSession,
    )

    request = Request({
        "type": "http",
        "method": "GET",
        "path": "/",
        "headers": [],
    })

    credentials = HTTPAuthorizationCredentials(
        scheme="Bearer",
        credentials="valid-test-token",
    )

    with pytest.raises(HTTPException) as exc:
        asyncio.run(
            security.get_current_user(request, credentials)
        )

    assert exc.value.status_code == 403
    assert exc.value.detail == "User account is deactivated"
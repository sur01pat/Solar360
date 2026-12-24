import asyncio
from uuid import uuid4

import pytest
from botocore.exceptions import ClientError

from app.modules.auth import invitation_service


class UsernameExistsException(Exception):
    pass


class FakeCognito:
    class exceptions:
        UsernameExistsException = UsernameExistsException

    def __init__(self, existing_user=None):
        self.existing_user = existing_user
        self.deleted = []
        self.created = False

    def admin_create_user(self, **kwargs):
        if self.existing_user is not None:
            raise UsernameExistsException()

        self.created = True
        return {
            "User": {
                "Attributes": [{"Name": "sub", "Value": "new-sub"}]
            }
        }

    def admin_get_user(self, **kwargs):
        return {"UserAttributes": self.existing_user}

    def admin_set_user_password(self, **kwargs):
        return None

    def admin_delete_user(self, **kwargs):
        self.deleted.append(kwargs["Username"])


class FakeSES:
    def send_email(self, **kwargs):
        raise ClientError(
            {"Error": {"Code": "MessageRejected", "Message": "Test failure"}},
            "SendEmail",
        )


def test_existing_matching_cognito_user_is_reused(monkeypatch):
    tenant_id = uuid4()
    cognito = FakeCognito(
        existing_user=[
            {"Name": "sub", "Value": "existing-sub"},
            {"Name": "custom:tenant_id", "Value": str(tenant_id)},
            {"Name": "custom:role", "Value": "sales"},
        ]
    )

    monkeypatch.setattr(
        invitation_service.boto3,
        "client",
        lambda service, **kwargs: cognito,
    )

    result = asyncio.run(
        invitation_service.invite_cognito_user(
            "existing@example.com",
            tenant_id,
            "sales",
            "http://localhost:5173",
        )
    )

    assert result["cognito_sub"] == "existing-sub"
    assert result["cognito_created"] is False
    assert result["invitation_sent"] is False
    assert cognito.deleted == []


def test_existing_cognito_user_from_another_tenant_is_rejected(
    monkeypatch,
):
    cognito = FakeCognito(
        existing_user=[
            {"Name": "sub", "Value": "existing-sub"},
            {"Name": "custom:tenant_id", "Value": str(uuid4())},
            {"Name": "custom:role", "Value": "sales"},
        ]
    )

    monkeypatch.setattr(
        invitation_service.boto3,
        "client",
        lambda service, **kwargs: cognito,
    )

    with pytest.raises(RuntimeError, match="another tenant"):
        asyncio.run(
            invitation_service.invite_cognito_user(
                "existing@example.com",
                uuid4(),
                "sales",
                "http://localhost:5173",
            )
        )

    assert cognito.deleted == []


def test_new_cognito_user_is_deleted_when_email_fails(monkeypatch):
    tenant_id = uuid4()
    cognito = FakeCognito()

    def fake_client(service, **kwargs):
        if service == "cognito-idp":
            return cognito
        if service == "ses":
            return FakeSES()
        raise AssertionError(f"Unexpected AWS service: {service}")

    monkeypatch.setattr(
        invitation_service.boto3,
        "client",
        fake_client,
    )

    with pytest.raises(RuntimeError, match="Unable to provision"):
        asyncio.run(
            invitation_service.invite_cognito_user(
                "new@example.com",
                tenant_id,
                "sales",
                "http://localhost:5173",
            )
        )

    assert cognito.deleted == ["new@example.com"]

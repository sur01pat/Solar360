import asyncio
import secrets
import string
from typing import Any
from uuid import UUID

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from app.core.config import settings


def _cognito_client():
    return boto3.client(
        "cognito-idp",
        region_name=settings.cognito_region,
    )


def _generate_initial_password() -> str:
    alphabet = string.ascii_letters + string.digits + "!@#$%^&*()-_=+"
    return "".join(secrets.choice(alphabet) for _ in range(40))


def _delete_cognito_user(email: str) -> None:
    _cognito_client().admin_delete_user(
        UserPoolId=settings.cognito_user_pool_id,
        Username=email,
    )


def _get_existing_cognito_user(
    email: str,
    tenant_id: UUID,
    role: str,
) -> str:
    response = _cognito_client().admin_get_user(
        UserPoolId=settings.cognito_user_pool_id,
        Username=email,
    )

    attributes = {
        item["Name"]: item["Value"]
        for item in response.get("UserAttributes", [])
    }

    existing_tenant = attributes.get("custom:tenant_id")
    existing_role = attributes.get("custom:role")
    cognito_sub = attributes.get("sub")

    if existing_tenant != str(tenant_id):
        raise RuntimeError(
            "Existing Cognito account belongs to another tenant"
        )

    if existing_role != role:
        raise RuntimeError(
            "Existing Cognito account has a different role"
        )

    if not cognito_sub:
        raise RuntimeError(
            "Existing Cognito account has no subject identifier"
        )

    return cognito_sub


def _create_cognito_user(
    email: str,
    tenant_id: UUID,
    role: str,
) -> tuple[str, bool]:
    client = _cognito_client()

    try:
        response = client.admin_create_user(
            UserPoolId=settings.cognito_user_pool_id,
            Username=email,
            UserAttributes=[
                {"Name": "email", "Value": email},
                {"Name": "email_verified", "Value": "true"},
                {"Name": "custom:tenant_id", "Value": str(tenant_id)},
                {"Name": "custom:role", "Value": role},
            ],
            MessageAction="SUPPRESS",
        )
    except client.exceptions.UsernameExistsException:
        return (
            _get_existing_cognito_user(email, tenant_id, role),
            False,
        )

    user = response["User"]
    cognito_sub = next(
        (
            attribute["Value"]
            for attribute in user["Attributes"]
            if attribute["Name"] == "sub"
        ),
        None,
    )

    if not cognito_sub:
        _delete_cognito_user(email)
        raise RuntimeError("Cognito did not return a user subject")

    try:
        client.admin_set_user_password(
            UserPoolId=settings.cognito_user_pool_id,
            Username=email,
            Password=_generate_initial_password(),
            Permanent=True,
        )
    except (BotoCoreError, ClientError):
        _delete_cognito_user(email)
        raise

    return cognito_sub, True


def _send_invitation_email(
    email: str,
    login_url: str,
) -> None:
    client = boto3.client(
        "ses",
        region_name=settings.cognito_region,
    )

    subject = "Your Solar360 account invitation"

    body_text = (
        "You have been invited to Solar360.\n\n"
        "To activate your account:\n"
        "1. Open the Solar360 login page.\n"
        "2. Select 'Forgot Password'.\n"
        "3. Follow the email verification steps to set your password.\n\n"
        f"Solar360 login: {login_url}\n\n"
        "If you were not expecting this invitation, "
        "please contact your Solar360 administrator."
    )

    client.send_email(
        Source=str(settings.ses_from_email),
        Destination={"ToAddresses": [email]},
        Message={
            "Subject": {"Data": subject, "Charset": "UTF-8"},
            "Body": {
                "Text": {"Data": body_text, "Charset": "UTF-8"}
            },
        },
    )


async def send_activation_email(
    email: str,
    login_url: str,
) -> None:
    """Send or resend the Solar360 account activation instructions."""
    await asyncio.to_thread(
        _send_invitation_email,
        email,
        login_url,
    )


async def invite_cognito_user(
    email: str,
    tenant_id: UUID,
    role: str,
    login_url: str,
) -> dict[str, Any]:
    try:
        cognito_sub, created = await asyncio.to_thread(
            _create_cognito_user,
            email,
            tenant_id,
            role,
        )

        if created:
            try:
                await asyncio.to_thread(
                    _send_invitation_email,
                    email,
                    login_url,
                )
            except (BotoCoreError, ClientError):
                await asyncio.to_thread(
                    _delete_cognito_user,
                    email,
                )
                raise

        return {
            "cognito_sub": cognito_sub,
            "email": email,
            "role": role,
            "invitation_sent": created,
            "cognito_created": created,
        }

    except (BotoCoreError, ClientError) as exc:
        raise RuntimeError(
            "Unable to provision the user or send the invitation"
        ) from exc


async def delete_created_cognito_user(email: str) -> None:
    """Delete a Cognito account created by a failed invitation transaction."""
    await asyncio.to_thread(_delete_cognito_user, email)

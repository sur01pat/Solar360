import asyncio
import logging
import re
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.core.config import settings
from app.core.database import AdminSessionLocal
from app.models.pending_registration import PendingRegistration
from app.models.tenant import Tenant
from app.models.user import User
from app.modules.auth.invitation_service import (
    _create_cognito_user,
    send_activation_email,
)

logger = logging.getLogger("solar360.provisioning")

DEMO_TRIAL_DAYS = 14
ADMIN_ROLE = "tenant_admin"
TENANT_NAMESPACE = uuid.UUID("b91a49a2-45e0-4e4d-99f5-0c0ef1e52b12")


def _tenant_id_for_registration(registration_id: uuid.UUID) -> uuid.UUID:
    return uuid.uuid5(
        TENANT_NAMESPACE,
        f"solar360-registration:{registration_id}",
    )


def _tenant_slug(company_name: str, tenant_id: uuid.UUID) -> str:
    base = re.sub(
        r"[^a-z0-9]+",
        "-",
        company_name.lower(),
    ).strip("-")

    base = (base or "solar360-demo")[:80].rstrip("-")
    return f"{base}-{tenant_id.hex[:8]}"


async def provision_verified_registration(
    registration_id: uuid.UUID,
) -> dict:
    async with AdminSessionLocal() as db:
        try:
            async with db.begin():
                result = await db.execute(
                    select(PendingRegistration)
                    .where(PendingRegistration.id == registration_id)
                    .with_for_update()
                )
                registration = result.scalar_one_or_none()

                if registration is None:
                    raise ValueError("Registration was not found")

                if registration.status == "provisioned":
                    return {
                        "status": "provisioned",
                        "tenant_id": str(registration.tenant_id),
                        "user_id": str(registration.user_id),
                    }

                if registration.email_verified_at is None:
                    raise ValueError("Email verification is required")

                if registration.status not in {
                    "verified",
                    "failed",
                    "provisioning",
                }:
                    raise ValueError(
                        "Registration is not eligible for provisioning"
                    )

                registration.status = "provisioning"
                registration.provisioning_error = None

                tenant_id = _tenant_id_for_registration(registration.id)

                tenant = await db.get(Tenant, tenant_id)

                if tenant is None:
                    now = datetime.now(timezone.utc)
                    tenant = Tenant(
                        id=tenant_id,
                        name=registration.company_name,
                        slug=_tenant_slug(
                            registration.company_name,
                            tenant_id,
                        ),
                        status="active",
                        plan="demo",
                        trial_started_at=now,
                        trial_ends_at=now + timedelta(
                            days=DEMO_TRIAL_DAYS
                        ),
                        settings={},
                    )
                    db.add(tenant)
                    await db.flush()

                cognito_sub, _ = await asyncio.to_thread(
                    _create_cognito_user,
                    registration.email,
                    tenant_id,
                    ADMIN_ROLE,
                )

                existing_user_result = await db.execute(
                    select(User).where(
                        User.tenant_id == tenant_id,
                        User.email == registration.email,
                    )
                )
                user = existing_user_result.scalar_one_or_none()

                if user is not None:
                    if user.cognito_sub != cognito_sub:
                        raise RuntimeError(
                            "Existing tenant user does not match Cognito"
                        )
                else:
                    user = User(
                        tenant_id=tenant_id,
                        cognito_sub=cognito_sub,
                        email=registration.email,
                        role=ADMIN_ROLE,
                        is_active=True,
                    )
                    db.add(user)
                    await db.flush()

                await send_activation_email(
                    registration.email,
                    settings.frontend_base_url.rstrip("/") + "/login",
                )

                registration.tenant_id = tenant_id
                registration.user_id = user.id
                registration.status = "provisioned"
                registration.provisioned_at = datetime.now(timezone.utc)
                registration.provisioning_error = None

            return {
                "status": "provisioned",
                "tenant_id": str(tenant_id),
                "user_id": str(user.id),
            }

        except ValueError:
            raise

        except Exception as exc:
            logger.exception(
                "Demo tenant provisioning failed for registration %s",
                registration_id,
            )

            try:
                async with db.begin():
                    result = await db.execute(
                        select(PendingRegistration)
                        .where(PendingRegistration.id == registration_id)
                        .with_for_update()
                    )
                    registration = result.scalar_one_or_none()

                    if (
                        registration is not None
                        and registration.status != "provisioned"
                    ):
                        registration.status = "failed"
                        registration.provisioning_error = (
                            f"{type(exc).__name__}: {exc}"
                        )[:1000]
            except Exception:
                logger.exception(
                    "Could not record provisioning failure for %s",
                    registration_id,
                )

            raise

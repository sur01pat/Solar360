import uuid
import asyncio
import hashlib
import hmac
import logging
import secrets
from datetime import datetime, timedelta, timezone

import boto3
from botocore.exceptions import BotoCoreError, ClientError
from sqlalchemy import select

from app.core.config import settings
from app.core.database import RegistrationSessionLocal
from app.models.pending_registration import PendingRegistration
from app.schemas.registration import RegistrationRequest

logger = logging.getLogger("solar360.registration")

OTP_TTL_MINUTES = 10
REGISTRATION_TTL_MINUTES = 30
RESEND_COOLDOWN_SECONDS = 60
MAX_RESENDS = 3


def _generate_otp() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def _hash_otp(registration_id: str, otp: str) -> str:
    message = f"{registration_id}:{otp}".encode()
    key = settings.registration_otp_secret.encode()
    return hmac.new(key, message, hashlib.sha256).hexdigest()


def _send_otp_email(email: str, otp: str) -> None:
    client = boto3.client(
        "ses",
        region_name=settings.cognito_region,
    )

    client.send_email(
        Source=str(settings.ses_from_email),
        Destination={"ToAddresses": [email]},
        Message={
            "Subject": {
                "Data": "Your Solar360 verification code",
                "Charset": "UTF-8",
            },
            "Body": {
                "Text": {
                    "Data": (
                        f"Your Solar360 verification code is {otp}.\n\n"
                        f"This code expires in {OTP_TTL_MINUTES} minutes.\n"
                        "Do not share this code with anyone.\n\n"
                        "If you did not request a Solar360 demo, "
                        "you can ignore this email."
                    ),
                    "Charset": "UTF-8",
                }
            },
        },
    )


async def start_registration(data: RegistrationRequest) -> str:
    now = datetime.now(timezone.utc)

    async with RegistrationSessionLocal() as session:
        async with session.begin():
            result = await session.execute(
                select(PendingRegistration)
                .where(
                    PendingRegistration.email == data.email,
                    PendingRegistration.status == "pending",
                    PendingRegistration.expires_at > now,
                )
                .order_by(PendingRegistration.created_at.desc())
                .limit(1)
            )
            registration = result.scalar_one_or_none()

            if registration:
                if registration.email_verified_at is not None:
                    raise ValueError("Registration is already verified")

                if registration.email_resends >= MAX_RESENDS:
                    raise ValueError("Resend limit reached. Try again later.")

                if registration.email_last_sent_at:
                    elapsed = (
                        now - registration.email_last_sent_at
                    ).total_seconds()
                    if elapsed < RESEND_COOLDOWN_SECONDS:
                        raise ValueError("Please wait before requesting another code.")

                registration.full_name = data.full_name
                registration.company_name = data.company_name
                registration.mobile = data.mobile
                registration.email_resends += 1
            else:
                registration = PendingRegistration(
                    full_name=data.full_name,
                    company_name=data.company_name,
                    email=data.email,
                    mobile=data.mobile,
                    status="pending",
                    expires_at=now + timedelta(
                        minutes=REGISTRATION_TTL_MINUTES
                    ),
                )
                session.add(registration)

            await session.flush()

            otp = _generate_otp()
            registration.email_code_hash = _hash_otp(
                str(registration.id),
                otp,
            )
            registration.email_code_expires_at = now + timedelta(
                minutes=OTP_TTL_MINUTES
            )
            registration.email_last_sent_at = now

            try:
                await asyncio.to_thread(
                    _send_otp_email,
                    data.email,
                    otp,
                )
            except (BotoCoreError, ClientError):
                logger.exception(
                    "Registration email delivery failed; registration_id=%s",
                    registration.id,
                )
                raise RuntimeError(
                    "Unable to send verification email. "
                    "Check SES sender and recipient verification."
                ) from None




    return str(registration.id)

MAX_EMAIL_ATTEMPTS = 5


async def verify_registration_email(
    registration_id: uuid.UUID,
    otp: str,
) -> str:
    now = datetime.now(timezone.utc)
    outcome = "invalid"

    async with RegistrationSessionLocal() as session:
        async with session.begin():
            registration = await session.get(
                PendingRegistration,
                registration_id,
            )

            if registration is None:
                outcome = "invalid"

            elif registration.email_verified_at is not None:
                if registration.status == "pending":
                    registration.status = "verified"
                outcome = "already_verified"

            elif registration.status != "pending":
                outcome = "invalid"

            elif registration.expires_at <= now:
                registration.status = "expired"
                registration.email_code_hash = None
                registration.email_code_expires_at = None
                outcome = "expired"

            elif registration.email_attempts >= MAX_EMAIL_ATTEMPTS:
                outcome = "locked"

            elif (
                registration.email_code_hash is None
                or registration.email_code_expires_at is None
                or registration.email_code_expires_at <= now
            ):
                registration.email_code_hash = None
                registration.email_code_expires_at = None
                outcome = "expired"

            elif not hmac.compare_digest(
                registration.email_code_hash,
                _hash_otp(str(registration.id), otp),
            ):
                registration.email_attempts += 1

                if registration.email_attempts >= MAX_EMAIL_ATTEMPTS:
                    registration.email_code_hash = None
                    registration.email_code_expires_at = None
                    outcome = "locked"
                else:
                    outcome = "invalid"

            else:
                registration.email_verified_at = now
                registration.status = "verified"
                registration.email_code_hash = None
                registration.email_code_expires_at = None
                registration.email_attempts = 0
                outcome = "verified"

    return outcome

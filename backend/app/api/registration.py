import logging

from botocore.exceptions import BotoCoreError, ClientError
from fastapi import APIRouter, HTTPException, status

from app.modules.auth.provisioning_service import provision_verified_registration
from app.modules.auth.registration_service import (
    start_registration,
    verify_registration_email,
)
from app.schemas.registration import (
    EmailVerificationRequest,
    EmailVerificationResponse,
    RegistrationRequest,
    RegistrationResponse,
)

logger = logging.getLogger("solar360.registration")

router = APIRouter(
    prefix="/api/public/registration",
    tags=["Public Registration"],
)


@router.post(
    "",
    response_model=RegistrationResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def register_demo(data: RegistrationRequest):
    try:
        registration_id = await start_registration(data)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=str(exc),
        ) from exc
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except (BotoCoreError, ClientError):
        logger.exception("Unexpected registration email error")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Unable to send verification email. Please try again later.",
        ) from None

    return RegistrationResponse(
        registration_id=registration_id,
        message="If the address can receive verification email, a code has been sent.",
    )


@router.post(
    "/verify-email",
    response_model=EmailVerificationResponse,
)
async def verify_email(data: EmailVerificationRequest):
    outcome = await verify_registration_email(
        data.registration_id,
        data.code,
    )

    messages = {
        "verified": "Email address verified successfully.",
        "already_verified": "Email address is already verified.",
        "expired": "Verification code or registration has expired.",
        "locked": "Too many incorrect attempts. Request a new verification code.",
        "invalid": "Invalid registration ID or verification code.",
    }

    if outcome == "invalid":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=messages[outcome],
        )

    if outcome == "expired":
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail=messages[outcome],
        )

    if outcome == "locked":
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=messages[outcome],
        )

    try:
        provisioning = await provision_verified_registration(
            data.registration_id
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except Exception:
        logger.exception(
            "Demo provisioning failed for registration %s",
            data.registration_id,
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Email verified, but workspace setup could not be completed. "
                "Please retry email verification shortly."
            ),
        ) from None

    return EmailVerificationResponse(
        message="Email verified. Your demo workspace is ready.",
        provisioning_status=provisioning["status"],
        tenant_id=provisioning["tenant_id"],
    )

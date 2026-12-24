import re
import uuid
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

import boto3
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models import Site, Survey, SurveyActivity, SurveyPhoto, User
from sqlalchemy import text


SCHEDULED = "Scheduled"
DRAFT = "Draft"
SUBMITTED = "Submitted"
RETURNED = "Returned for Clarification"
APPROVED = "Approved"

REVIEW_ROLES = {"tenant_admin", "project_manager"}
SURVEY_ROLES = REVIEW_ROLES | {"survey_engineer"}
ALLOWED_PHOTO_TYPES = {"image/jpeg", "image/png", "image/webp"}
UPLOAD_URL_EXPIRY = 900


async def get_actor(
    db: AsyncSession,
    current_user: dict[str, Any],
    tenant_id: UUID,
) -> User:
    result = await db.execute(
        select(User).where(
            User.cognito_sub == current_user["id"],
            User.tenant_id == tenant_id,
            User.is_active.is_(True),
        )
    )
    actor = result.scalar_one_or_none()
    if actor is None:
        raise HTTPException(403, "Active user account not found")
    return actor


def check_role(actor: User, allowed_roles: set[str]) -> None:
    if actor.role not in allowed_roles:
        raise HTTPException(403, "You are not authorized to perform this action")


async def get_survey(
    db: AsyncSession,
    survey_id: UUID,
    tenant_id: UUID,
    actor: User,
) -> Survey:
    result = await db.execute(
        select(Survey).where(
            Survey.id == survey_id,
            Survey.tenant_id == tenant_id,
        )
    )
    survey = result.scalar_one_or_none()

    if survey is None:
        raise HTTPException(404, "Survey not found")

    if actor.role == "survey_engineer":
        if survey.assigned_engineer_id != actor.id:
            raise HTTPException(404, "Survey not found")
    elif actor.role not in REVIEW_ROLES:
        raise HTTPException(403, "You are not authorized to access surveys")

    return survey


async def list_surveys(
    db: AsyncSession,
    tenant_id: UUID,
    actor: User,
) -> list[Survey]:
    check_role(actor, SURVEY_ROLES)

    query = select(Survey).where(Survey.tenant_id == tenant_id)

    if actor.role == "survey_engineer":
        query = query.where(Survey.assigned_engineer_id == actor.id)

    result = await db.execute(query.order_by(Survey.created_at.desc()))
    return list(result.scalars().all())


async def create_survey(
    db: AsyncSession,
    tenant_id: UUID,
    actor: User,
    site_id: UUID,
    assigned_engineer_id: UUID,
    scheduled_at: datetime | None,
) -> Survey:
    check_role(actor, REVIEW_ROLES)

    site_result = await db.execute(
        select(Site).where(
            Site.id == site_id,
            Site.tenant_id == tenant_id,
        )
    )
    if site_result.scalar_one_or_none() is None:
        raise HTTPException(404, "Site not found")

    engineer_result = await db.execute(
        select(User).where(
            User.id == assigned_engineer_id,
            User.tenant_id == tenant_id,
            User.is_active.is_(True),
            User.role == "survey_engineer",
        )
    )
    if engineer_result.scalar_one_or_none() is None:
        raise HTTPException(400, "Assigned user must be an active Survey Engineer")

    survey = Survey(
        tenant_id=tenant_id,
        site_id=site_id,
        assigned_engineer_id=assigned_engineer_id,
        scheduled_at=scheduled_at,
        status=SCHEDULED,
    )
    db.add(survey)
    await db.flush()

    await add_activity(
        db, tenant_id, survey.id, actor.id,
        "created", "Survey scheduled and assigned",
    )
    await db.commit()

    await db.execute(
        text("SELECT set_config('app.current_tenant_id', :tenant_id, true)"),
        {"tenant_id": str(tenant_id)},
    )

    await db.refresh(survey)
    
    return survey


async def add_activity(
    db: AsyncSession,
    tenant_id: UUID,
    survey_id: UUID,
    actor_id: UUID,
    activity_type: str,
    description: str,
) -> None:
    db.add(
        SurveyActivity(
            tenant_id=tenant_id,
            survey_id=survey_id,
            actor_user_id=actor_id,
            activity_type=activity_type,
            description=description,
        )
    )


async def update_draft(
    db: AsyncSession,
    survey: Survey,
    tenant_id: UUID,
    actor: User,
    changes: dict[str, Any],
) -> Survey:
    if actor.role != "survey_engineer":
        raise HTTPException(403, "Only the assigned Survey Engineer can edit survey details")

    if survey.assigned_engineer_id != actor.id:
        raise HTTPException(404, "Survey not found")

    if survey.status not in {SCHEDULED, DRAFT, RETURNED}:
        raise HTTPException(409, "Survey cannot be edited in its current status")

    if not changes:
        return survey

    latitude = changes.get("gps_latitude", survey.gps_latitude)
    longitude = changes.get("gps_longitude", survey.gps_longitude)

    if (latitude is None) != (longitude is None):
        raise HTTPException(422, "GPS latitude and longitude must be provided together")

    change_summary = "; ".join(
        f"{field}: {getattr(survey, field)!r} -> {value!r}"
        for field, value in changes.items()
    )

    for field, value in changes.items():
        setattr(survey, field, value)

    if survey.status == SCHEDULED:
        survey.status = DRAFT

    await add_activity(
        db,
        tenant_id,
        survey.id,
        actor.id,
        "draft_updated",
        f"Survey fields updated: {change_summary}",
    )

    
    await db.commit()

    await db.execute(
        text("SELECT set_config('app.current_tenant_id', :tenant_id, true)"),
        {"tenant_id": str(tenant_id)},
    )

    await db.refresh(survey)
    
    
    return survey


async def submit_survey(
    db: AsyncSession,
    survey: Survey,
    tenant_id: UUID,
    actor: User,
) -> Survey:
    if actor.role != "survey_engineer" or survey.assigned_engineer_id != actor.id:
        raise HTTPException(403, "Only the assigned Survey Engineer can submit this survey")

    if survey.status not in {DRAFT, RETURNED}:
        raise HTTPException(409, "Only draft or returned surveys can be submitted")

    survey.status = SUBMITTED
    await add_activity(
        db, tenant_id, survey.id, actor.id,
        "submitted", "Survey submitted for review",
    )
    
    
    await db.commit()

    await db.execute(
        text("SELECT set_config('app.current_tenant_id', :tenant_id, true)"),
        {"tenant_id": str(tenant_id)},
    )

    await db.refresh(survey)
    
    
    return survey


async def return_survey(
    db: AsyncSession,
    survey: Survey,
    tenant_id: UUID,
    actor: User,
    comments: str,
) -> Survey:
    check_role(actor, REVIEW_ROLES)

    if survey.status != SUBMITTED:
        raise HTTPException(409, "Only submitted surveys can be returned")

    survey.status = RETURNED
    await add_activity(
        db, tenant_id, survey.id, actor.id,
        "returned", f"Returned for clarification: {comments.strip()}",
    )
    
    await db.commit()

    await db.execute(
        text("SELECT set_config('app.current_tenant_id', :tenant_id, true)"),
        {"tenant_id": str(tenant_id)},
    )

    await db.refresh(survey)
    
    
    return survey


async def approve_survey(
    db: AsyncSession,
    survey: Survey,
    tenant_id: UUID,
    actor: User,
) -> Survey:
    check_role(actor, REVIEW_ROLES)

    if survey.status != SUBMITTED:
        raise HTTPException(409, "Only submitted surveys can be approved")

    survey.status = APPROVED
    await add_activity(
        db, tenant_id, survey.id, actor.id,
        "approved", "Survey approved",
    )
    
    await db.commit()

    await db.execute(
        text("SELECT set_config('app.current_tenant_id', :tenant_id, true)"),
        {"tenant_id": str(tenant_id)},
    )

    await db.refresh(survey)
        
    return survey


def generate_photo_upload_url(
    tenant_id: UUID,
    survey_id: UUID,
    file_name: str,
    content_type: str,
) -> tuple[str, str]:
    if content_type not in ALLOWED_PHOTO_TYPES:
        raise HTTPException(415, "Unsupported photo type")

    safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", file_name)
    photo_id = uuid.uuid4()
    s3_key = (
        f"tenants/{tenant_id}/surveys/{survey_id}/photos/"
        f"{photo_id}/{safe_name}"
    )

    client = boto3.client("s3", region_name=settings.aws_region)
    upload_url = client.generate_presigned_url(
        "put_object",
        Params={
            "Bucket": settings.s3_bucket_name,
            "Key": s3_key,
            "ContentType": content_type,
        },
        ExpiresIn=UPLOAD_URL_EXPIRY,
    )
    return s3_key, upload_url


async def register_photo(
    db: AsyncSession,
    survey: Survey,
    tenant_id: UUID,
    actor: User,
    s3_key: str,
    file_name: str,
    content_type: str,
    file_size_bytes: int | None,
) -> SurveyPhoto:
    if actor.role != "survey_engineer" or survey.assigned_engineer_id != actor.id:
        raise HTTPException(403, "Only the assigned Survey Engineer can attach photos")

    if survey.status not in {SCHEDULED, DRAFT, RETURNED}:
        raise HTTPException(409, "Photos cannot be attached in the current survey status")

    expected_prefix = f"tenants/{tenant_id}/surveys/{survey.id}/photos/"
    if not s3_key.startswith(expected_prefix):
        raise HTTPException(400, "Photo key does not belong to this survey")

    if content_type not in ALLOWED_PHOTO_TYPES:
        raise HTTPException(415, "Unsupported photo type")

    client = boto3.client("s3", region_name=settings.aws_region)
    try:
        metadata = client.head_object(
            Bucket=settings.s3_bucket_name,
            Key=s3_key,
        )
    except Exception as exc:
        raise HTTPException(400, "Uploaded photo could not be verified in S3") from exc

    actual_size = metadata.get("ContentLength")
    actual_type = metadata.get("ContentType")

    if actual_type != content_type:
        raise HTTPException(400, "Uploaded photo content type does not match")

    if file_size_bytes is not None and actual_size != file_size_bytes:
        raise HTTPException(400, "Uploaded photo size does not match")

    photo = SurveyPhoto(
        tenant_id=tenant_id,
        survey_id=survey.id,
        s3_key=s3_key,
        file_name=file_name,
        content_type=content_type,
        file_size_bytes=actual_size,
    )
    db.add(photo)
    await add_activity(
        db, tenant_id, survey.id, actor.id,
        "photo_added", f"Photo attached: {file_name}",
    )
    
    await db.commit()

    await db.execute(
        text("SELECT set_config('app.current_tenant_id', :tenant_id, true)"),
        {"tenant_id": str(tenant_id)},
    )

    await db.refresh(photo)
    return photo

def generate_photo_view_url(photo: SurveyPhoto) -> str:
    client = boto3.client("s3", region_name=settings.aws_region)
    return client.generate_presigned_url(
        "get_object",
        Params={
            "Bucket": settings.s3_bucket_name,
            "Key": photo.s3_key,
        },
        ExpiresIn=UPLOAD_URL_EXPIRY,
    )


from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import require_role
from app.models import SurveyActivity, SurveyPhoto
from app.models.customer import Customer
from app.models.site import Site
from app.models.user import User
from app.modules.surveys import survey_service
from app.schemas.survey import (
    SurveyCreate,
    SurveyDraftUpdate,
    SurveyEngineerLookupResponse,
    SurveyPhotoRegisterRequest,
    SurveyPhotoResponse,
    SurveyPhotoUploadRequest,
    SurveyPhotoUploadUrlResponse,
    SurveyPhotoViewUrlResponse,
    SurveyResponse,
    SurveyReturnRequest,
    SurveySiteLookupResponse,
)

router = APIRouter(prefix="/api/v1/surveys", tags=["Survey Management"])

survey_roles = (
    "tenant_admin",
    "project_manager",
    "survey_engineer",
)

user_dependency = Depends(require_role(*survey_roles))
db_dependency = Depends(get_db)


async def build_response(
    db: AsyncSession,
    survey,
) -> SurveyResponse:
    await db.execute(
        text(
            "SELECT set_config("
            "'app.current_tenant_id', :tenant_id, true)"
        ),
        {"tenant_id": str(survey.tenant_id)},
    )

    site_result = await db.execute(
        select(
            Customer.name,
            Site.address,
            Site.latitude,
            Site.longitude,
        )
        .join(Customer, Customer.id == Site.customer_id)
        .where(
            Site.id == survey.site_id,
            Site.tenant_id == survey.tenant_id,
            Customer.tenant_id == survey.tenant_id,
        )
    )
    site_details = site_result.one_or_none()

    if site_details is None:
        raise HTTPException(
            status_code=404,
            detail="Survey site not found",
        )

    photos_result = await db.execute(
        select(SurveyPhoto)
        .where(
            SurveyPhoto.survey_id == survey.id,
            SurveyPhoto.tenant_id == survey.tenant_id,
        )
        .order_by(SurveyPhoto.created_at)
    )

    activities_result = await db.execute(
        select(SurveyActivity)
        .where(
            SurveyActivity.survey_id == survey.id,
            SurveyActivity.tenant_id == survey.tenant_id,
        )
        .order_by(SurveyActivity.created_at)
    )

    return SurveyResponse(
        **{
            field: getattr(survey, field)
            for field in SurveyResponse.model_fields
            if field not in {
                "photos",
                "activities",
                "customer_name",
                "site_address",
                "site_latitude",
                "site_longitude",
            }
        },
        customer_name=site_details.name,
        site_address=site_details.address,
        site_latitude=site_details.latitude,
        site_longitude=site_details.longitude,
        photos=[
            SurveyPhotoResponse.model_validate(photo)
            for photo in photos_result.scalars().all()
        ],
        activities=activities_result.scalars().all(),
    )


async def get_request_actor(
    db: AsyncSession,
    current_user: dict[str, Any],
):
    tenant_id = UUID(current_user["tenant_id"])
    actor = await survey_service.get_actor(db, current_user, tenant_id)
    return tenant_id, actor

lookup_dependency = Depends(
    require_role("tenant_admin", "project_manager")
)


@router.get(
    "/lookup/sites",
    response_model=list[SurveySiteLookupResponse],
)
async def list_survey_sites(
    current_user: dict[str, Any] = lookup_dependency,
    db: AsyncSession = db_dependency,
):
    tenant_id = UUID(current_user["tenant_id"])

    result = await db.execute(
        select(
            Site.id,
            Customer.name.label("customer_name"),
            Site.address,
            Site.latitude,
            Site.longitude,
        )
        .join(Customer, Customer.id == Site.customer_id)
        .where(
            Site.tenant_id == tenant_id,
            Customer.tenant_id == tenant_id,
        )
        .order_by(Customer.name, Site.address)
    )

    return [
        SurveySiteLookupResponse(**row._mapping)
        for row in result.all()
    ]


@router.get(
    "/lookup/engineers",
    response_model=list[SurveyEngineerLookupResponse],
)
async def list_survey_engineers(
    current_user: dict[str, Any] = lookup_dependency,
    db: AsyncSession = db_dependency,
):
    tenant_id = UUID(current_user["tenant_id"])

    result = await db.execute(
        select(User.id, User.email)
        .where(
            User.tenant_id == tenant_id,
            User.role == "survey_engineer",
            User.is_active.is_(True),
        )
        .order_by(User.email)
    )

    return [
        SurveyEngineerLookupResponse(**row._mapping)
        for row in result.all()
    ]

@router.get("/", response_model=list[SurveyResponse])
async def list_surveys(
    current_user: dict[str, Any] = user_dependency,
    db: AsyncSession = db_dependency,
):
    tenant_id, actor = await get_request_actor(db, current_user)
    surveys = await survey_service.list_surveys(db, tenant_id, actor)
    return [await build_response(db, survey) for survey in surveys]


@router.post(
    "/",
    response_model=SurveyResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_survey(
    payload: SurveyCreate,
    current_user: dict[str, Any] = user_dependency,
    db: AsyncSession = db_dependency,
):
    tenant_id, actor = await get_request_actor(db, current_user)

    survey = await survey_service.create_survey(
        db,
        tenant_id,
        actor,
        payload.site_id,
        payload.assigned_engineer_id,
        payload.scheduled_at,
    )
    return await build_response(db, survey)


@router.get("/{survey_id}", response_model=SurveyResponse)
async def get_survey_detail(
    survey_id: UUID,
    current_user: dict[str, Any] = user_dependency,
    db: AsyncSession = db_dependency,
):
    tenant_id, actor = await get_request_actor(db, current_user)
    survey = await survey_service.get_survey(db, survey_id, tenant_id, actor)
    return await build_response(db, survey)


@router.patch("/{survey_id}", response_model=SurveyResponse)
async def save_survey_draft(
    survey_id: UUID,
    payload: SurveyDraftUpdate,
    current_user: dict[str, Any] = user_dependency,
    db: AsyncSession = db_dependency,
):
    tenant_id, actor = await get_request_actor(db, current_user)
    survey = await survey_service.get_survey(db, survey_id, tenant_id, actor)

    survey = await survey_service.update_draft(
        db,
        survey,
        tenant_id,
        actor,
        payload.model_dump(exclude_unset=True),
    )
    return await build_response(db, survey)


@router.post("/{survey_id}/submit", response_model=SurveyResponse)
async def submit_survey(
    survey_id: UUID,
    current_user: dict[str, Any] = user_dependency,
    db: AsyncSession = db_dependency,
):
    tenant_id, actor = await get_request_actor(db, current_user)
    survey = await survey_service.get_survey(db, survey_id, tenant_id, actor)
    survey = await survey_service.submit_survey(db, survey, tenant_id, actor)
    return await build_response(db, survey)


@router.post("/{survey_id}/return", response_model=SurveyResponse)
async def return_survey(
    survey_id: UUID,
    payload: SurveyReturnRequest,
    current_user: dict[str, Any] = user_dependency,
    db: AsyncSession = db_dependency,
):
    tenant_id, actor = await get_request_actor(db, current_user)
    survey = await survey_service.get_survey(db, survey_id, tenant_id, actor)
    survey = await survey_service.return_survey(
        db, survey, tenant_id, actor, payload.comments
    )
    return await build_response(db, survey)


@router.post("/{survey_id}/approve", response_model=SurveyResponse)
async def approve_survey(
    survey_id: UUID,
    current_user: dict[str, Any] = user_dependency,
    db: AsyncSession = db_dependency,
):
    tenant_id, actor = await get_request_actor(db, current_user)
    survey = await survey_service.get_survey(db, survey_id, tenant_id, actor)
    survey = await survey_service.approve_survey(db, survey, tenant_id, actor)
    return await build_response(db, survey)


@router.post(
    "/{survey_id}/photos/upload-url",
    response_model=SurveyPhotoUploadUrlResponse,
)
async def create_photo_upload_url(
    survey_id: UUID,
    payload: SurveyPhotoUploadRequest,
    current_user: dict[str, Any] = user_dependency,
    db: AsyncSession = db_dependency,
):
    tenant_id, actor = await get_request_actor(db, current_user)
    survey = await survey_service.get_survey(db, survey_id, tenant_id, actor)

    if actor.role != "survey_engineer" or survey.assigned_engineer_id != actor.id:
        raise HTTPException(403, "Only the assigned Survey Engineer can upload photos")

    s3_key, upload_url = survey_service.generate_photo_upload_url(
        tenant_id,
        survey.id,
        payload.file_name,
        payload.content_type,
    )

    return SurveyPhotoUploadUrlResponse(
        upload_url=upload_url,
        s3_key=s3_key,
        expires_in=survey_service.UPLOAD_URL_EXPIRY,
    )


@router.post(
    "/{survey_id}/photos",
    response_model=SurveyPhotoResponse,
    status_code=status.HTTP_201_CREATED,
)
async def register_survey_photo(
    survey_id: UUID,
    payload: SurveyPhotoRegisterRequest,
    current_user: dict[str, Any] = user_dependency,
    db: AsyncSession = db_dependency,
):
    tenant_id, actor = await get_request_actor(db, current_user)
    survey = await survey_service.get_survey(db, survey_id, tenant_id, actor)

    photo = await survey_service.register_photo(
        db,
        survey,
        tenant_id,
        actor,
        payload.s3_key,
        payload.file_name,
        payload.content_type,
        payload.file_size_bytes,
    )
    return SurveyPhotoResponse.model_validate(photo)


@router.get(
    "/{survey_id}/photos/{photo_id}/view-url",
    response_model=SurveyPhotoViewUrlResponse,
)
async def create_photo_view_url(
    survey_id: UUID,
    photo_id: UUID,
    current_user: dict[str, Any] = user_dependency,
    db: AsyncSession = db_dependency,
):
    tenant_id, actor = await get_request_actor(db, current_user)
    survey = await survey_service.get_survey(
        db, survey_id, tenant_id, actor
    )

    result = await db.execute(
        select(SurveyPhoto).where(
            SurveyPhoto.id == photo_id,
            SurveyPhoto.survey_id == survey.id,
            SurveyPhoto.tenant_id == tenant_id,
        )
    )
    photo = result.scalar_one_or_none()

    if photo is None:
        raise HTTPException(status_code=404, detail="Survey photo not found")

    view_url = survey_service.generate_photo_view_url(photo)

    return SurveyPhotoViewUrlResponse(
        view_url=view_url,
        expires_in=survey_service.UPLOAD_URL_EXPIRY,
    )


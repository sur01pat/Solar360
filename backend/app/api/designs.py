from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import require_role
from app.models.design import DesignAttachment
from app.modules.design import design_service
from app.schemas.design import (
    DesignAttachmentRegisterRequest,
    DesignAttachmentResponse,
    DesignAttachmentUploadRequest,
    DesignBomItemResponse,
    DesignBomReplaceRequest,
    DesignClearanceRequest,
    DesignCreate,
    DesignDetailResponse,
    DesignResponse,
    DesignUpdate,
    DesignUploadUrlResponse,
    DesignViewUrlResponse,
)

router = APIRouter(tags=["Solar Design"])

user_dependency = Depends(
    require_role(
        "tenant_admin",
        "design_engineer",
        "project_manager",
        "read_only",
    )
)
edit_dependency = Depends(require_role("tenant_admin", "design_engineer"))
approve_dependency = Depends(require_role("tenant_admin", "project_manager"))
clearance_dependency = Depends(require_role("tenant_admin", "project_manager"))
db_dependency = Depends(get_db)


@router.get(
    "/api/v1/projects/{project_id}/designs",
    response_model=list[DesignResponse],
)
async def list_project_designs(
    project_id: UUID,
    current_user: dict[str, Any] = user_dependency,
    db: AsyncSession = db_dependency,
):
    tenant_id = UUID(current_user["tenant_id"])
    actor = await design_service.get_actor(db, current_user, tenant_id)
    return await design_service.list_project_designs(
        db, project_id, tenant_id, actor
    )


@router.post(
    "/api/v1/projects/{project_id}/designs",
    response_model=DesignResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_design(
    project_id: UUID,
    payload: DesignCreate,
    current_user: dict[str, Any] = edit_dependency,
    db: AsyncSession = db_dependency,
):
    tenant_id = UUID(current_user["tenant_id"])
    actor = await design_service.get_actor(db, current_user, tenant_id)
    return await design_service.create_design(
        db, project_id, tenant_id, actor, payload.model_dump()
    )


@router.get(
    "/api/v1/designs/{design_id}",
    response_model=DesignDetailResponse,
)
async def get_design(
    design_id: UUID,
    current_user: dict[str, Any] = user_dependency,
    db: AsyncSession = db_dependency,
):
    tenant_id = UUID(current_user["tenant_id"])
    actor = await design_service.get_actor(db, current_user, tenant_id)
    return await design_service.get_design_detail(
        db, design_id, tenant_id, actor
    )


@router.patch(
    "/api/v1/designs/{design_id}",
    response_model=DesignResponse,
)
async def update_design(
    design_id: UUID,
    payload: DesignUpdate,
    current_user: dict[str, Any] = edit_dependency,
    db: AsyncSession = db_dependency,
):
    tenant_id = UUID(current_user["tenant_id"])
    actor = await design_service.get_actor(db, current_user, tenant_id)
    return await design_service.update_design(
        db,
        design_id,
        tenant_id,
        actor,
        payload.model_dump(exclude_unset=True),
    )


@router.put(
    "/api/v1/designs/{design_id}/bom",
    response_model=list[DesignBomItemResponse],
)
async def replace_design_bom(
    design_id: UUID,
    payload: DesignBomReplaceRequest,
    current_user: dict[str, Any] = edit_dependency,
    db: AsyncSession = db_dependency,
):
    tenant_id = UUID(current_user["tenant_id"])
    actor = await design_service.get_actor(db, current_user, tenant_id)
    design = await design_service.get_design(db, design_id, tenant_id)
    design_service.check_role(actor, design_service.EDIT_ROLES)
    return await design_service.replace_bom_draft(
        db, design, tenant_id,
        [item.model_dump() for item in payload.items],
    )


@router.put(
    "/api/v1/designs/{design_id}/clearances",
    response_model=DesignResponse,
)
async def update_design_clearances(
    design_id: UUID,
    payload: DesignClearanceRequest,
    current_user: dict[str, Any] = clearance_dependency,
    db: AsyncSession = db_dependency,
):
    tenant_id = UUID(current_user["tenant_id"])
    actor = await design_service.get_actor(db, current_user, tenant_id)
    design = await design_service.get_design(db, design_id, tenant_id)
    return await design_service.update_clearances(
        db,
        design,
        actor,
        payload.structural_clearance_confirmed,
        payload.electrical_clearance_confirmed,
    )


@router.post(
    "/api/v1/designs/{design_id}/submit",
    response_model=DesignResponse,
)
async def submit_design(
    design_id: UUID,
    current_user: dict[str, Any] = edit_dependency,
    db: AsyncSession = db_dependency,
):
    tenant_id = UUID(current_user["tenant_id"])
    actor = await design_service.get_actor(db, current_user, tenant_id)
    design = await design_service.get_design(db, design_id, tenant_id)
    return await design_service.submit_design(db, design, actor)


@router.post(
    "/api/v1/designs/{design_id}/approve",
    response_model=DesignResponse,
)
async def approve_design(
    design_id: UUID,
    current_user: dict[str, Any] = approve_dependency,
    db: AsyncSession = db_dependency,
):
    tenant_id = UUID(current_user["tenant_id"])
    actor = await design_service.get_actor(db, current_user, tenant_id)
    design = await design_service.get_design(db, design_id, tenant_id)
    return await design_service.approve_design(
        db, design, tenant_id, actor
    )


@router.post(
    "/api/v1/designs/{design_id}/attachments/upload-url",
    response_model=DesignUploadUrlResponse,
)
async def create_attachment_upload_url(
    design_id: UUID,
    payload: DesignAttachmentUploadRequest,
    current_user: dict[str, Any] = edit_dependency,
    db: AsyncSession = db_dependency,
):
    tenant_id = UUID(current_user["tenant_id"])
    actor = await design_service.get_actor(db, current_user, tenant_id)
    design = await design_service.get_design(db, design_id, tenant_id)
    design_service.check_role(actor, design_service.EDIT_ROLES)
    if design.status != "Draft":
        raise HTTPException(409, "Attachments can only be added to Draft designs")

    s3_key, upload_url = design_service.generate_attachment_upload_url(
        tenant_id,
        design.id,
        payload.file_name,
        payload.content_type,
        payload.attachment_type,
    )
    return DesignUploadUrlResponse(
        upload_url=upload_url,
        s3_key=s3_key,
        expires_in=design_service.UPLOAD_URL_EXPIRY,
    )


@router.post(
    "/api/v1/designs/{design_id}/attachments",
    response_model=DesignAttachmentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def register_design_attachment(
    design_id: UUID,
    payload: DesignAttachmentRegisterRequest,
    current_user: dict[str, Any] = edit_dependency,
    db: AsyncSession = db_dependency,
):
    tenant_id = UUID(current_user["tenant_id"])
    actor = await design_service.get_actor(db, current_user, tenant_id)
    design = await design_service.get_design(db, design_id, tenant_id)
    design_service.check_role(actor, design_service.EDIT_ROLES)
    return await design_service.register_attachment(
        db,
        design,
        tenant_id,
        payload.s3_key,
        payload.file_name,
        payload.content_type,
        payload.attachment_type,
        payload.file_size_bytes,
    )


@router.get(
    "/api/v1/designs/{design_id}/attachments/{attachment_id}/view-url",
    response_model=DesignViewUrlResponse,
)
async def create_attachment_view_url(
    design_id: UUID,
    attachment_id: UUID,
    current_user: dict[str, Any] = user_dependency,
    db: AsyncSession = db_dependency,
):
    tenant_id = UUID(current_user["tenant_id"])
    actor = await design_service.get_actor(db, current_user, tenant_id)
    design = await design_service.get_design(db, design_id, tenant_id)
    design_service.check_role(actor, design_service.VIEW_ROLES)

    result = await db.execute(
        select(DesignAttachment).where(
            DesignAttachment.id == attachment_id,
            DesignAttachment.design_record_id == design.id,
            DesignAttachment.tenant_id == tenant_id,
        )
    )
    attachment = result.scalar_one_or_none()
    if attachment is None:
        raise HTTPException(404, "Design attachment not found")

    return DesignViewUrlResponse(
        view_url=design_service.generate_attachment_view_url(attachment),
        expires_in=design_service.UPLOAD_URL_EXPIRY,
    )

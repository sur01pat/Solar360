import re
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any
from uuid import UUID

import boto3
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.design import DesignAttachment, DesignBomItem, DesignRecord
from app.models.inventory import Material
from app.models.project import Project
from app.models.user import User

VIEW_ROLES = {"tenant_admin", "design_engineer", "project_manager", "read_only"}
EDIT_ROLES = {"tenant_admin", "design_engineer"}
APPROVE_ROLES = {"tenant_admin", "project_manager"}

UPLOAD_URL_EXPIRY = 900
MAX_ATTACHMENT_SIZE = 25 * 1024 * 1024

ALLOWED_ATTACHMENT_TYPES = {
    "panel_layout": {
        "application/pdf", "image/jpeg", "image/png",
    },
    "structure_drawing": {
        "application/pdf", "image/jpeg", "image/png",
    },
    "electrical_diagram": {
        "application/pdf", "image/jpeg", "image/png",
    },
    "other": {
        "application/pdf", "image/jpeg", "image/png",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    },
}


def check_role(actor: User, allowed: set[str]) -> None:
    if actor.role not in allowed:
        raise HTTPException(403, "You are not authorized to perform this action")


async def get_actor(
    db: AsyncSession, current_user: dict[str, Any], tenant_id: UUID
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


async def get_project(
    db: AsyncSession, project_id: UUID, tenant_id: UUID
) -> Project:
    result = await db.execute(
        select(Project).where(
            Project.id == project_id,
            Project.tenant_id == tenant_id,
        )
    )
    project = result.scalar_one_or_none()
    if project is None:
        raise HTTPException(404, "Project not found")
    return project


async def get_design(
    db: AsyncSession, design_id: UUID, tenant_id: UUID
) -> DesignRecord:
    result = await db.execute(
        select(DesignRecord).where(
            DesignRecord.id == design_id,
            DesignRecord.tenant_id == tenant_id,
        )
    )
    design = result.scalar_one_or_none()
    if design is None:
        raise HTTPException(404, "Design record not found")
    return design


def validate_capacity(
    panel_quantity: int,
    panel_wattage_wp: Decimal,
    supplied_capacity_kwp: Decimal,
) -> Decimal:
    calculated = (
        Decimal(panel_quantity) * Decimal(panel_wattage_wp) / Decimal("1000")
    )
    difference = abs(supplied_capacity_kwp - calculated)
    if calculated <= 0 or difference > calculated * Decimal("0.01"):
        raise HTTPException(
            422,
            detail={
                "message": "DC capacity does not match panel quantity and wattage",
                "calculated_capacity_kwp": str(calculated),
                "allowed_deviation_percent": 1,
            },
        )
    return calculated.quantize(Decimal("0.001"))


async def list_project_designs(
    db: AsyncSession, project_id: UUID, tenant_id: UUID, actor: User
) -> list[DesignRecord]:
    check_role(actor, VIEW_ROLES)
    await get_project(db, project_id, tenant_id)
    result = await db.execute(
        select(DesignRecord)
        .where(
            DesignRecord.project_id == project_id,
            DesignRecord.tenant_id == tenant_id,
        )
        .order_by(DesignRecord.version.desc())
    )
    return list(result.scalars().all())


async def get_design_detail(
    db: AsyncSession, design_id: UUID, tenant_id: UUID, actor: User
) -> dict[str, Any]:
    check_role(actor, VIEW_ROLES)
    design = await get_design(db, design_id, tenant_id)

    attachments_result = await db.execute(
        select(DesignAttachment).where(
            DesignAttachment.design_record_id == design.id,
            DesignAttachment.tenant_id == tenant_id,
        ).order_by(DesignAttachment.created_at)
    )
    bom_result = await db.execute(
        select(DesignBomItem).where(
            DesignBomItem.design_record_id == design.id,
            DesignBomItem.tenant_id == tenant_id,
        ).order_by(DesignBomItem.line_number)
    )
    versions_result = await db.execute(
        select(DesignRecord).where(
            DesignRecord.project_id == design.project_id,
            DesignRecord.tenant_id == tenant_id,
        ).order_by(DesignRecord.version.desc())
    )
    return {
        "design": design,
        "attachments": list(attachments_result.scalars().all()),
        "bom_items": list(bom_result.scalars().all()),
        "versions": list(versions_result.scalars().all()),
    }


async def create_design(
    db: AsyncSession,
    project_id: UUID,
    tenant_id: UUID,
    actor: User,
    payload: dict[str, Any],
) -> DesignRecord:
    check_role(actor, EDIT_ROLES)
    await get_project(db, project_id, tenant_id)

    latest_result = await db.execute(
        select(DesignRecord)
        .where(
            DesignRecord.project_id == project_id,
            DesignRecord.tenant_id == tenant_id,
        )
        .order_by(DesignRecord.version.desc())
        .limit(1)
    )
    latest = latest_result.scalar_one_or_none()
    if latest and latest.status != "Approved":
        raise HTTPException(
            409, "The latest design must be approved before creating a new version"
        )

    version = latest.version + 1 if latest else 1
    capacity = validate_capacity(
        payload["panel_quantity"],
        Decimal(str(payload["panel_wattage_wp"])),
        Decimal(str(payload["dc_capacity_kwp"])),
    )

    design = DesignRecord(
        tenant_id=tenant_id,
        project_id=project_id,
        version=version,
        title=payload["title"],
        design_notes=payload.get("design_notes"),
        panel_quantity=payload["panel_quantity"],
        panel_wattage_wp=Decimal(str(payload["panel_wattage_wp"])),
        dc_capacity_kwp=capacity,
        inverter_capacity_kw=payload.get("inverter_capacity_kw"),
        status="Draft",
        structural_clearance_confirmed=False,
        electrical_clearance_confirmed=False,
    )
    db.add(design)
    await db.commit()
    await db.refresh(design)
    return design


async def update_design(
    db: AsyncSession,
    design_id: UUID,
    tenant_id: UUID,
    actor: User,
    changes: dict[str, Any],
) -> DesignRecord:
    check_role(actor, EDIT_ROLES)
    design = await get_design(db, design_id, tenant_id)
    if design.status != "Draft":
        raise HTTPException(409, "Only Draft designs can be edited")

    allowed = {
        "title", "design_notes", "panel_quantity", "panel_wattage_wp",
        "dc_capacity_kwp", "inverter_capacity_kw",
    }
    unknown = set(changes) - allowed
    if unknown:
        raise HTTPException(422, f"Fields cannot be changed: {sorted(unknown)}")

    quantity = changes.get("panel_quantity", design.panel_quantity)
    wattage = Decimal(str(changes.get("panel_wattage_wp", design.panel_wattage_wp)))
    supplied_capacity = Decimal(
        str(changes.get("dc_capacity_kwp", design.dc_capacity_kwp))
    )
    calculated_capacity = validate_capacity(quantity, wattage, supplied_capacity)

    for key, value in changes.items():
        if key in allowed and key not in {
            "panel_quantity", "panel_wattage_wp", "dc_capacity_kwp"
        }:
            setattr(design, key, value)

    design.panel_quantity = quantity
    design.panel_wattage_wp = wattage
    design.dc_capacity_kwp = calculated_capacity

    await db.commit()
    await db.refresh(design)
    return design


async def replace_bom_draft(
    db: AsyncSession,
    design: DesignRecord,
    tenant_id: UUID,
    items: list[dict[str, Any]],
) -> list[DesignBomItem]:
    if design.status != "Draft":
        raise HTTPException(409, "BoM can only be changed while design is Draft")

    material_ids = [item["material_id"] for item in items]
    if len(material_ids) != len(set(material_ids)):
        raise HTTPException(422, "A material can appear only once in the BoM")

    materials_result = await db.execute(
        select(Material).where(
            Material.id.in_(material_ids),
            Material.tenant_id == tenant_id,
            Material.is_active.is_(True),
        )
    ) if material_ids else None
    materials = {
        material.id: material
        for material in materials_result.scalars().all()
    } if materials_result else {}

    if set(material_ids) != set(materials):
        raise HTTPException(
            422, "One or more BoM materials are unavailable in this tenant"
        )

    existing_result = await db.execute(
        select(DesignBomItem).where(
            DesignBomItem.design_record_id == design.id,
            DesignBomItem.tenant_id == tenant_id,
        )
    )
    for old_item in existing_result.scalars().all():
        await db.delete(old_item)

    # Flush deletions before inserting replacement line numbers.
    await db.flush()

    created = []
    for index, item in enumerate(items, start=1):
        material = materials[item["material_id"]]
        quantity = Decimal(str(item["quantity"]))
        if quantity <= 0:
            raise HTTPException(422, "BoM quantity must be greater than zero")

        row = DesignBomItem(
            tenant_id=tenant_id,
            design_record_id=design.id,
            material_id=material.id,
            line_number=index,
            material_sku=material.sku,
            material_name=material.name,
            unit_of_measure=material.unit_of_measure,
            quantity=quantity,
            notes=item.get("notes"),
        )
        db.add(row)
        created.append(row)

    await db.commit()
    for row in created:
        await db.refresh(row)
    return created


async def submit_design(
    db: AsyncSession, design: DesignRecord, actor: User
) -> DesignRecord:
    check_role(actor, EDIT_ROLES)
    if design.status != "Draft":
        raise HTTPException(409, "Only Draft designs can be submitted")
    design.status = "Review"
    await db.commit()
    await db.refresh(design)
    return design


async def approve_design(
    db: AsyncSession,
    design: DesignRecord,
    tenant_id: UUID,
    actor: User,
) -> DesignRecord:
    check_role(actor, APPROVE_ROLES)
    if design.status != "Review":
        raise HTTPException(409, "Only designs in Review can be approved")
    if not (
        design.structural_clearance_confirmed
        and design.electrical_clearance_confirmed
    ):
        raise HTTPException(
            422,
            "Structural and electrical clearance confirmations are required",
        )

    bom_result = await db.execute(
        select(DesignBomItem).where(
            DesignBomItem.design_record_id == design.id,
            DesignBomItem.tenant_id == tenant_id,
        )
    )
    bom_items = list(bom_result.scalars().all())
    if not bom_items:
        raise HTTPException(422, "Add at least one BoM item before approval")

    material_ids = {item.material_id for item in bom_items}
    material_result = await db.execute(
        select(Material).where(
            Material.id.in_(material_ids),
            Material.tenant_id == tenant_id,
            Material.is_active.is_(True),
        )
    )
    valid_material_ids = {m.id for m in material_result.scalars().all()}
    if material_ids != valid_material_ids:
        raise HTTPException(422, "BoM contains an unavailable catalogue material")

    design.status = "Approved"
    design.approved_by_user_id = actor.id
    design.approved_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(design)
    return design


def generate_attachment_upload_url(
    tenant_id: UUID,
    design_id: UUID,
    file_name: str,
    content_type: str,
    attachment_type: str,
) -> tuple[str, str]:
    allowed = ALLOWED_ATTACHMENT_TYPES.get(attachment_type)
    if not allowed or content_type not in allowed:
        raise HTTPException(415, "Unsupported design attachment type")

    safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", file_name)
    attachment_id = uuid.uuid4()
    s3_key = (
        f"tenants/{tenant_id}/designs/{design_id}/attachments/"
        f"{attachment_id}/{safe_name}"
    )
    client = boto3.client("s3", region_name=settings.aws_region)
    url = client.generate_presigned_url(
        "put_object",
        Params={
            "Bucket": settings.s3_bucket_name,
            "Key": s3_key,
            "ContentType": content_type,
        },
        ExpiresIn=UPLOAD_URL_EXPIRY,
    )
    return s3_key, url


async def register_attachment(
    db: AsyncSession,
    design: DesignRecord,
    tenant_id: UUID,
    s3_key: str,
    file_name: str,
    content_type: str,
    attachment_type: str,
    file_size_bytes: int | None,
) -> DesignAttachment:
    if design.status != "Draft":
        raise HTTPException(409, "Attachments can only be added to Draft designs")

    allowed = ALLOWED_ATTACHMENT_TYPES.get(attachment_type)
    if not allowed or content_type not in allowed:
        raise HTTPException(415, "Unsupported design attachment type")

    expected_prefix = (
        f"tenants/{tenant_id}/designs/{design.id}/attachments/"
    )
    if not s3_key.startswith(expected_prefix):
        raise HTTPException(400, "Attachment key does not belong to this design")

    client = boto3.client("s3", region_name=settings.aws_region)
    try:
        metadata = client.head_object(
            Bucket=settings.s3_bucket_name,
            Key=s3_key,
        )
    except Exception as exc:
        raise HTTPException(
            400, "Uploaded attachment could not be verified in S3"
        ) from exc

    actual_size = metadata.get("ContentLength")
    if metadata.get("ContentType") != content_type:
        raise HTTPException(400, "Attachment content type does not match")
    if not actual_size or actual_size > MAX_ATTACHMENT_SIZE:
        raise HTTPException(413, "Attachment exceeds the 25 MB limit")
    if file_size_bytes is not None and actual_size != file_size_bytes:
        raise HTTPException(400, "Attachment size does not match")

    attachment = DesignAttachment(
        tenant_id=tenant_id,
        design_record_id=design.id,
        s3_key=s3_key,
        file_name=file_name,
        content_type=content_type,
        attachment_type=attachment_type,
        file_size_bytes=actual_size,
    )
    db.add(attachment)
    await db.commit()
    await db.refresh(attachment)
    return attachment


def generate_attachment_view_url(attachment: DesignAttachment) -> str:
    client = boto3.client("s3", region_name=settings.aws_region)
    return client.generate_presigned_url(
        "get_object",
        Params={
            "Bucket": settings.s3_bucket_name,
            "Key": attachment.s3_key,
        },
        ExpiresIn=UPLOAD_URL_EXPIRY,
    )



async def update_clearances(
    db: AsyncSession,
    design: DesignRecord,
    actor: User,
    structural_confirmed: bool,
    electrical_confirmed: bool,
) -> DesignRecord:
    check_role(actor, APPROVE_ROLES)
    if design.status != "Review":
        raise HTTPException(409, "Clearances can only be recorded while the design is in Review")

    design.structural_clearance_confirmed = structural_confirmed
    design.electrical_clearance_confirmed = electrical_confirmed
    await db.commit()
    await db.refresh(design)
    return design

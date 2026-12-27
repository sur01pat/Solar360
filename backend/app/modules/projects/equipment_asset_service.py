from collections import Counter
from typing import Any
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import EquipmentAsset, Project, User
from app.modules.projects import project_service


async def list_project_assets(
    db: AsyncSession,
    project_id: UUID,
    tenant_id: UUID,
) -> list[EquipmentAsset]:
    await project_service.get_project(db, project_id, tenant_id)

    result = await db.execute(
        select(EquipmentAsset)
        .where(
            EquipmentAsset.project_id == project_id,
            EquipmentAsset.tenant_id == tenant_id,
        )
        .order_by(EquipmentAsset.created_at.desc())
    )
    return list(result.scalars().all())


async def _raise_serial_conflict(
    db: AsyncSession,
    tenant_id: UUID,
    serial_number: str,
) -> None:
    result = await db.execute(
        select(EquipmentAsset, Project.name)
        .join(
            Project,
            (Project.id == EquipmentAsset.project_id)
            & (Project.tenant_id == EquipmentAsset.tenant_id),
        )
        .where(
            EquipmentAsset.tenant_id == tenant_id,
            EquipmentAsset.serial_number == serial_number,
        )
    )
    existing = result.first()

    if existing:
        asset, project_name = existing
        raise HTTPException(
            status_code=422,
            detail={
                "message": "Equipment serial number is already registered",
                "serial_number": serial_number,
                "conflicting_project_id": str(asset.project_id),
                "conflicting_project": project_name,
            },
        )

    raise HTTPException(
        status_code=422,
        detail={
            "message": "Equipment serial number conflicts with an existing registration",
            "serial_number": serial_number,
        },
    )


async def bulk_register_assets(
    db: AsyncSession,
    project_id: UUID,
    tenant_id: UUID,
    actor: User,
    payload: dict[str, Any],
) -> list[EquipmentAsset]:
    project_service.check_role(actor, project_service.MANAGEMENT_ROLES)
    await project_service.get_project(db, project_id, tenant_id)

    entries = payload["assets"]
    serial_numbers = [entry["serial_number"].strip() for entry in entries]

    if any(not serial for serial in serial_numbers):
        raise HTTPException(422, "Serial numbers cannot be blank")

    duplicates = [
        serial
        for serial, count in Counter(serial_numbers).items()
        if count > 1
    ]
    if duplicates:
        raise HTTPException(
            status_code=422,
            detail={
                "message": "Duplicate serial numbers in submitted batch",
                "serial_numbers": duplicates,
            },
        )

    for entry in entries:
        start = entry.get("warranty_start_date")
        end = entry.get("warranty_end_date")
        if start and end and end < start:
            raise HTTPException(
                status_code=422,
                detail={
                    "message": "Warranty end date cannot precede warranty start date",
                    "serial_number": entry["serial_number"],
                },
            )

    for serial_number in serial_numbers:
        existing = await db.execute(
            select(EquipmentAsset.id).where(
                EquipmentAsset.tenant_id == tenant_id,
                EquipmentAsset.serial_number == serial_number,
            )
        )
        if existing.scalar_one_or_none() is not None:
            await _raise_serial_conflict(db, tenant_id, serial_number)

    assets = [
        EquipmentAsset(
            tenant_id=tenant_id,
            project_id=project_id,
            serial_number=serial_number,
            installation_date=entry.get("installation_date"),
            warranty_start_date=entry.get("warranty_start_date"),
            warranty_end_date=entry.get("warranty_end_date"),
            notes=entry.get("notes"),
        )
        for serial_number, entry in zip(serial_numbers, entries)
    ]

    db.add_all(assets)

    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        await db.execute(
            text("SELECT set_config('app.current_tenant_id', :tenant_id, true)"),
            {"tenant_id": str(tenant_id)},
        )
        for serial_number in serial_numbers:
            existing = await db.execute(
                select(EquipmentAsset.id).where(
                    EquipmentAsset.tenant_id == tenant_id,
                    EquipmentAsset.serial_number == serial_number,
                )
            )
            if existing.scalar_one_or_none() is not None:
                await _raise_serial_conflict(db, tenant_id, serial_number)
        raise

    await db.execute(
        text("SELECT set_config('app.current_tenant_id', :tenant_id, true)"),
        {"tenant_id": str(tenant_id)},
    )

    for asset in assets:
        await db.refresh(asset)

    return assets

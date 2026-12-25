from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException

from app.modules.design.design_service import (
    approve_design,
    replace_bom_draft,
    validate_capacity,
)


def test_capacity_mismatch_returns_422():
    with pytest.raises(HTTPException) as exc:
        validate_capacity(
            panel_quantity=10,
            panel_wattage_wp=Decimal("550"),
            supplied_capacity_kwp=Decimal("4.0"),
        )

    assert exc.value.status_code == 422


@pytest.mark.asyncio
async def test_approval_without_clearances_returns_422():
    design = SimpleNamespace(
        status="Review",
        structural_clearance_confirmed=False,
        electrical_clearance_confirmed=True,
    )
    actor = SimpleNamespace(role="project_manager", id=uuid4())
    db = AsyncMock()

    with pytest.raises(HTTPException) as exc:
        await approve_design(db, design, uuid4(), actor)

    assert exc.value.status_code == 422
    db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_bom_links_catalogue_material_and_snapshots_fields():
    tenant_id = uuid4()
    design_id = uuid4()
    material_id = uuid4()

    material = SimpleNamespace(
        id=material_id,
        sku="SOLAR-MOD-550",
        name="550W Solar Module",
        unit_of_measure="unit",
        is_active=True,
    )

    material_result = MagicMock()
    material_result.scalars.return_value.all.return_value = [material]

    existing_result = MagicMock()
    existing_result.scalars.return_value.all.return_value = []

    db = AsyncMock()
    db.execute = AsyncMock(
        side_effect=[material_result, existing_result]
    )
    db.add = MagicMock()

    design = SimpleNamespace(id=design_id, status="Draft")

    rows = await replace_bom_draft(
        db,
        design,
        tenant_id,
        [{
            "material_id": material_id,
            "quantity": Decimal("10"),
            "notes": "PV modules",
        }],
    )

    assert len(rows) == 1
    assert rows[0].material_id == material_id
    assert rows[0].material_sku == "SOLAR-MOD-550"
    assert rows[0].material_name == "550W Solar Module"
    assert rows[0].unit_of_measure == "unit"
    assert rows[0].quantity == Decimal("10")

    db.add.assert_called_once()
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_design_engineer_cannot_update_review_clearances():
    from app.modules.design.design_service import update_clearances

    design = SimpleNamespace(status="Review")
    actor = SimpleNamespace(role="design_engineer", id=uuid4())
    db = AsyncMock()

    with pytest.raises(HTTPException) as exc:
        await update_clearances(db, design, actor, True, True)

    assert exc.value.status_code == 403
    db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_design_engineer_cannot_approve_design():
    design = SimpleNamespace(status="Review")
    actor = SimpleNamespace(role="design_engineer", id=uuid4())
    db = AsyncMock()

    with pytest.raises(HTTPException) as exc:
        await approve_design(db, design, uuid4(), actor)

    assert exc.value.status_code == 403
    db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_approval_without_bom_returns_422():
    tenant_id = uuid4()
    design = SimpleNamespace(
        id=uuid4(),
        status="Review",
        structural_clearance_confirmed=True,
        electrical_clearance_confirmed=True,
    )
    actor = SimpleNamespace(role="project_manager", id=uuid4())

    empty_result = MagicMock()
    empty_result.scalars.return_value.all.return_value = []

    db = AsyncMock()
    db.execute = AsyncMock(return_value=empty_result)

    with pytest.raises(HTTPException) as exc:
        await approve_design(db, design, tenant_id, actor)

    assert exc.value.status_code == 422
    assert "BoM" in exc.value.detail
    db.commit.assert_not_awaited()

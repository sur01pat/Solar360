
from collections.abc import Sequence
from copy import deepcopy
from datetime import date
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import require_role
from app.models.customer import Customer
from app.models.lead import Lead
from app.models.proposal import Proposal, ProposalLineItem
from app.models.site import Site
from app.models.tenant import Tenant
from app.modules.proposals.pdf_service import generate_proposal_pdf
from app.modules.proposals.pricing_service import calculate_line_item
from app.schemas.proposal import (
    ProposalCreate,
    ProposalDecisionRequest,
    ProposalDraftUpdate,
    ProposalIssueRequest,
    ProposalLineItemResponse,
    ProposalResponse,
    TaxRateCreate,
    TaxRateResponse,
    TaxRateUpdate,
)

router = APIRouter(prefix="/api/v1/proposals", tags=["Proposals"])

read_dependency = Depends(require_role("tenant_admin", "sales", "read_only"))
write_dependency = Depends(require_role("tenant_admin", "sales"))
db_dependency = Depends(get_db)


async def _get_tenant(
    db: AsyncSession,
    tenant_id: UUID,
) -> Tenant:
    result = await db.execute(
        select(Tenant).where(Tenant.id == tenant_id)
    )
    tenant = result.scalar_one_or_none()

    if tenant is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tenant not found",
        )

    return tenant


def _get_active_tax_rate(
    tenant: Tenant,
    tax_rate_id: UUID,
) -> dict[str, Any]:
    settings = tenant.settings or {}
    proposal_settings = settings.get("proposal", {})
    rates = proposal_settings.get("tax_rates", [])

    rate = next(
        (
            item
            for item in rates
            if item["id"] == str(tax_rate_id) and item["is_active"]
        ),
        None,
    )

    if rate is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Selected tax rate is unavailable or inactive",
        )

    return rate


async def _validate_references(
    db: AsyncSession,
    tenant_id: UUID,
    payload: ProposalCreate,
) -> None:
    customer_result = await db.execute(
        select(Customer).where(
            Customer.id == payload.customer_id,
            Customer.tenant_id == tenant_id,
        )
    )
    if customer_result.scalar_one_or_none() is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Customer not found",
        )

    site_result = await db.execute(
        select(Site).where(
            Site.id == payload.site_id,
            Site.customer_id == payload.customer_id,
            Site.tenant_id == tenant_id,
        )
    )
    if site_result.scalar_one_or_none() is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Site not found for this customer",
        )

    if payload.lead_id is not None:
        lead_result = await db.execute(
            select(Lead).where(
                Lead.id == payload.lead_id,
                Lead.tenant_id == tenant_id,
            )
        )
        if lead_result.scalar_one_or_none() is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Lead not found",
            )


def _build_line_item(
    tenant_id: UUID,
    proposal_id: UUID,
    item: Any,
    tax_rate: dict[str, Any],
) -> ProposalLineItem:
    tax_percentage = Decimal(str(tax_rate["percentage"]))

    amounts = calculate_line_item(
        quantity=item.quantity,
        unit_price=item.unit_price,
        discount_percentage=item.discount_percentage,
        tax_percentage=tax_percentage,
    )

    return ProposalLineItem(
        tenant_id=tenant_id,
        proposal_id=proposal_id,
        description=item.description.strip(),
        make_model=item.make_model,
        quantity=item.quantity,
        unit=item.unit.strip(),
        unit_price=item.unit_price,
        discount_percentage=item.discount_percentage,
        tax_rate_id=item.tax_rate_id,
        tax_rate_name=tax_rate["name"],
        tax_percentage=tax_percentage,
        **amounts,
    )


def _proposal_response(
    proposal: Proposal,
    line_items: Sequence[ProposalLineItem],
) -> ProposalResponse:
    return ProposalResponse(
        **{
            key: getattr(proposal, key)
            for key in (
                "id",
                "customer_id",
                "site_id",
                "lead_id",
                "previous_version_id",
                "version",
                "status",
                "currency",
                "issue_date",
                "validity_date",
                "subtotal",
                "discount_total",
                "tax_total",
                "grand_total",
                "is_locked",
                "customer_comments",
            )
        },
        line_items=[
            ProposalLineItemResponse.model_validate(item)
            for item in line_items
        ],
    )


@router.post(
    "/",
    response_model=ProposalResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_proposal(
    payload: ProposalCreate,
    current_user: dict[str, Any] = write_dependency,
    db: AsyncSession = db_dependency,
):
    tenant_id = UUID(current_user["tenant_id"])

    await _validate_references(db, tenant_id, payload)
    tenant = await _get_tenant(db, tenant_id)

    proposal = Proposal(
        tenant_id=tenant_id,
        customer_id=payload.customer_id,
        site_id=payload.site_id,
        lead_id=payload.lead_id,
        version=1,
        status="draft",
        currency="INR",
        subtotal=Decimal("0.00"),
        discount_total=Decimal("0.00"),
        tax_total=Decimal("0.00"),
        grand_total=Decimal("0.00"),
        is_locked=False,
    )

    db.add(proposal)
    await db.flush()

    line_items: list[ProposalLineItem] = []

    try:
        for item in payload.line_items:
            tax_rate = _get_active_tax_rate(tenant, item.tax_rate_id)
            line_item = _build_line_item(
                tenant_id,
                proposal.id,
                item,
                tax_rate,
            )
            db.add(line_item)
            line_items.append(line_item)

        proposal.subtotal = sum(
            (item.gross_amount for item in line_items),
            Decimal("0.00"),
        )
        proposal.discount_total = sum(
            (item.discount_amount for item in line_items),
            Decimal("0.00"),
        )
        proposal.tax_total = sum(
            (item.tax_amount for item in line_items),
            Decimal("0.00"),
        )
        proposal.grand_total = sum(
            (item.line_total for item in line_items),
            Decimal("0.00"),
        )

        await db.flush()
        await db.commit()

    except ValueError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
    except Exception:
        await db.rollback()
        raise


    return _proposal_response(proposal, line_items)



@router.put("/{proposal_id}/draft", response_model=ProposalResponse)
async def update_proposal_draft(
    proposal_id: UUID,
    payload: ProposalDraftUpdate,
    current_user: dict[str, Any] = write_dependency,
    db: AsyncSession = db_dependency,
):
    tenant_id = UUID(current_user["tenant_id"])

    try:
        result = await db.execute(
            select(Proposal)
            .where(
                Proposal.id == proposal_id,
                Proposal.tenant_id == tenant_id,
            )
            .with_for_update()
        )
        proposal = result.scalar_one_or_none()

        if proposal is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Proposal not found",
            )

        if proposal.status != "draft" or proposal.is_locked:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Only unlocked draft proposals can be updated",
            )

        tenant = await _get_tenant(db, tenant_id)

        existing_result = await db.execute(
            select(ProposalLineItem).where(
                ProposalLineItem.proposal_id == proposal_id,
                ProposalLineItem.tenant_id == tenant_id,
                ProposalLineItem.is_active.is_(True),
            )
        )
        existing_items = existing_result.scalars().all()

        # Retain previous records while removing them from the active draft.
        for existing_item in existing_items:
            existing_item.is_active = False

        new_items: list[ProposalLineItem] = []

        for item in payload.line_items:
            tax_rate = _get_active_tax_rate(tenant, item.tax_rate_id)
            line_item = _build_line_item(
                tenant_id,
                proposal_id,
                item,
                tax_rate,
            )
            db.add(line_item)
            new_items.append(line_item)

        proposal.subtotal = sum(
            (item.gross_amount for item in new_items),
            Decimal("0.00"),
        )
        proposal.discount_total = sum(
            (item.discount_amount for item in new_items),
            Decimal("0.00"),
        )
        proposal.tax_total = sum(
            (item.tax_amount for item in new_items),
            Decimal("0.00"),
        )
        proposal.grand_total = sum(
            (item.line_total for item in new_items),
            Decimal("0.00"),
        )

        await db.flush()
        await db.commit()

    except HTTPException:
        await db.rollback()
        raise
    except ValueError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
    except Exception:
        await db.rollback()
        raise

    return _proposal_response(proposal, new_items)


@router.post("/{proposal_id}/revise", response_model=ProposalResponse, status_code=status.HTTP_201_CREATED)
async def revise_proposal(
    proposal_id: UUID,
    current_user: dict[str, Any] = write_dependency,
    db: AsyncSession = db_dependency,
):
    tenant_id = UUID(current_user["tenant_id"])

    try:
        result = await db.execute(
            select(Proposal)
            .where(
                Proposal.id == proposal_id,
                Proposal.tenant_id == tenant_id,
            )
            .with_for_update()
        )
        previous = result.scalar_one_or_none()

        if previous is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Proposal not found",
            )

        if previous.status != "issued" or not previous.is_locked:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Only issued, locked proposals can be revised",
            )

        successor_result = await db.execute(
            select(Proposal.id).where(
                Proposal.previous_version_id == previous.id,
                Proposal.tenant_id == tenant_id,
            )
        )
        if successor_result.scalar_one_or_none() is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A revision already exists for this proposal version",
            )

        items_result = await db.execute(
            select(ProposalLineItem)
            .where(
                ProposalLineItem.proposal_id == previous.id,
                ProposalLineItem.tenant_id == tenant_id,
                ProposalLineItem.is_active.is_(True),
            )
            .order_by(ProposalLineItem.created_at)
        )
        previous_items = items_result.scalars().all()

        revised = Proposal(
            tenant_id=tenant_id,
            customer_id=previous.customer_id,
            site_id=previous.site_id,
            lead_id=previous.lead_id,
            previous_version_id=previous.id,
            version=previous.version + 1,
            status="draft",
            currency=previous.currency,
            issue_date=None,
            validity_date=None,
            subtotal=previous.subtotal,
            discount_total=previous.discount_total,
            tax_total=previous.tax_total,
            grand_total=previous.grand_total,
            is_locked=False,
        )
        db.add(revised)
        await db.flush()

        revised_items = []
        for item in previous_items:
            cloned_item = ProposalLineItem(
                tenant_id=tenant_id,
                proposal_id=revised.id,
                description=item.description,
                make_model=item.make_model,
                quantity=item.quantity,
                unit=item.unit,
                unit_price=item.unit_price,
                discount_percentage=item.discount_percentage,
                tax_rate_id=item.tax_rate_id,
                tax_rate_name=item.tax_rate_name,
                tax_percentage=item.tax_percentage,
                gross_amount=item.gross_amount,
                discount_amount=item.discount_amount,
                taxable_amount=item.taxable_amount,
                tax_amount=item.tax_amount,
                line_total=item.line_total,
                is_active=True,
            )
            db.add(cloned_item)
            revised_items.append(cloned_item)

        await db.flush()
        await db.commit()

    except HTTPException:
        await db.rollback()
        raise
    except Exception:
        await db.rollback()
        raise

    return _proposal_response(revised, revised_items)


@router.post("/{proposal_id}/issue", response_model=ProposalResponse)
async def issue_proposal(
    proposal_id: UUID,
    payload: ProposalIssueRequest,
    current_user: dict[str, Any] = write_dependency,
    db: AsyncSession = db_dependency,
):
    tenant_id = UUID(current_user["tenant_id"])

    try:
        result = await db.execute(
            select(Proposal)
            .where(
                Proposal.id == proposal_id,
                Proposal.tenant_id == tenant_id,
            )
            .with_for_update()
        )
        proposal = result.scalar_one_or_none()

        if proposal is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Proposal not found",
            )

        if proposal.status != "draft" or proposal.is_locked:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Only unlocked draft proposals can be issued",
            )

        issue_date = date.today()
        if payload.validity_date < issue_date:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Validity date cannot be before the issue date",
            )

        proposal.issue_date = issue_date
        proposal.validity_date = payload.validity_date
        proposal.status = "issued"
        proposal.is_locked = True

        await db.flush()

        items_result = await db.execute(
            select(ProposalLineItem).where(
                ProposalLineItem.proposal_id == proposal_id,
                ProposalLineItem.tenant_id == tenant_id,
                ProposalLineItem.is_active.is_(True),
            )
        )
        line_items = items_result.scalars().all()

        await db.commit()

    except HTTPException:
        await db.rollback()
        raise
    except Exception:
        await db.rollback()
        raise

    return _proposal_response(proposal, line_items)

@router.post("/{proposal_id}/decision", response_model=ProposalResponse)
async def record_proposal_decision(
    proposal_id: UUID,
    payload: ProposalDecisionRequest,
    current_user: dict[str, Any] = write_dependency,
    db: AsyncSession = db_dependency,
):
    tenant_id = UUID(current_user["tenant_id"])

    try:
        result = await db.execute(
            select(Proposal)
            .where(
                Proposal.id == proposal_id,
                Proposal.tenant_id == tenant_id,
            )
            .with_for_update()
        )
        proposal = result.scalar_one_or_none()

        if proposal is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Proposal not found",
            )

        if proposal.status != "issued" or not proposal.is_locked:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A decision can only be recorded against an issued proposal",
            )

        proposal.status = payload.decision
        proposal.customer_comments = payload.customer_comments
        proposal.is_locked = True

        items_result = await db.execute(
            select(ProposalLineItem)
            .where(
                ProposalLineItem.proposal_id == proposal_id,
                ProposalLineItem.tenant_id == tenant_id,
                ProposalLineItem.is_active.is_(True),
            )
            .order_by(ProposalLineItem.created_at)
        )
        line_items = items_result.scalars().all()

        await db.commit()

    except HTTPException:
        await db.rollback()
        raise
    except Exception:
        await db.rollback()
        raise

    return _proposal_response(proposal, line_items)

@router.get("/", response_model=list[ProposalResponse])
async def list_proposals(
    current_user: dict[str, Any] = read_dependency,
    db: AsyncSession = db_dependency,
):
    tenant_id = UUID(current_user["tenant_id"])

    result = await db.execute(
        select(Proposal)
        .where(Proposal.tenant_id == tenant_id)
        .order_by(Proposal.created_at.desc())
    )
    proposals = result.scalars().all()

    responses = []
    for proposal in proposals:
        items_result = await db.execute(
            select(ProposalLineItem)
            .where(
                ProposalLineItem.proposal_id == proposal.id,
                ProposalLineItem.tenant_id == tenant_id,
                ProposalLineItem.is_active.is_(True),
            )
            .order_by(ProposalLineItem.created_at)
        )
        responses.append(
            _proposal_response(proposal, items_result.scalars().all())
        )

    return responses

def _get_tax_rates(tenant: Tenant) -> list[dict[str, Any]]:
    settings = tenant.settings or {}
    proposal_settings = settings.get("proposal", {})
    return proposal_settings.get("tax_rates", [])


@router.get("/tax-rates", response_model=list[TaxRateResponse])
async def list_tax_rates(
    current_user: dict[str, Any] = read_dependency,
    db: AsyncSession = db_dependency,
):
    tenant = await _get_tenant(
        db,
        UUID(current_user["tenant_id"]),
    )

    return [
        TaxRateResponse(
            id=UUID(str(rate["id"])),
            name=str(rate["name"]),
            percentage=Decimal(str(rate["percentage"])),
            is_active=bool(rate["is_active"]),
        )
        for rate in _get_tax_rates(tenant)
    ]


@router.post(
    "/tax-rates",
    response_model=TaxRateResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_tax_rate(
    payload: TaxRateCreate,
    current_user: dict[str, Any] = write_dependency,
    db: AsyncSession = db_dependency,
):
    tenant_id = UUID(current_user["tenant_id"])

    result = await db.execute(
        select(Tenant)
        .where(Tenant.id == tenant_id)
        .with_for_update()
    )
    tenant = result.scalar_one_or_none()

    if tenant is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tenant not found",
        )

    settings_data = deepcopy(tenant.settings or {})
    proposal_settings = dict(settings_data.get("proposal", {}))
    tax_rates = list(proposal_settings.get("tax_rates", []))

    new_rate = {
        "id": str(uuid4()),
        "name": payload.name,
        "percentage": str(payload.percentage),
        "is_active": True,
    }

    tax_rates.append(new_rate)
    proposal_settings["tax_rates"] = tax_rates
    settings_data["proposal"] = proposal_settings
    tenant.settings = settings_data

    await db.commit()

    return TaxRateResponse(
        id=UUID(str(new_rate["id"])),
        name=payload.name,
        percentage=payload.percentage,
        is_active=True,
    )


@router.patch(
    "/tax-rates/{tax_rate_id}",
    response_model=TaxRateResponse,
)
async def update_tax_rate(
    tax_rate_id: UUID,
    payload: TaxRateUpdate,
    current_user: dict[str, Any] = write_dependency,
    db: AsyncSession = db_dependency,
):
    tenant_id = UUID(current_user["tenant_id"])

    result = await db.execute(
        select(Tenant)
        .where(Tenant.id == tenant_id)
        .with_for_update()
    )
    tenant = result.scalar_one_or_none()

    if tenant is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tenant not found",
        )

    settings_data = deepcopy(tenant.settings or {})
    proposal_settings = dict(settings_data.get("proposal", {}))
    tax_rates = list(proposal_settings.get("tax_rates", []))

    updated_rate = None

    for rate in tax_rates:
        if UUID(str(rate["id"])) == tax_rate_id:  
            changes = payload.model_dump(exclude_unset=True)
            if "percentage" in changes and changes["percentage"] is not None:
                changes["percentage"] = str(changes["percentage"])
            rate.update(changes)
            updated_rate = rate
            break

    if updated_rate is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tax rate not found",
        )

    proposal_settings["tax_rates"] = tax_rates
    settings_data["proposal"] = proposal_settings
    tenant.settings = settings_data

    await db.commit()

    return TaxRateResponse(
        id=UUID(str(updated_rate["id"])),
        name=str(updated_rate["name"]),
        percentage=Decimal(str(updated_rate["percentage"])),
        is_active=bool(updated_rate["is_active"]),
    )

@router.get("/{proposal_id}", response_model=ProposalResponse)
async def get_proposal(
    proposal_id: UUID,
    current_user: dict[str, Any] = read_dependency,
    db: AsyncSession = db_dependency,
):
    tenant_id = UUID(current_user["tenant_id"])

    result = await db.execute(
        select(Proposal).where(
            Proposal.id == proposal_id,
            Proposal.tenant_id == tenant_id,
        )
    )
    proposal = result.scalar_one_or_none()

    if proposal is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Proposal not found",
        )

    items_result = await db.execute(
        select(ProposalLineItem)
        .where(
            ProposalLineItem.proposal_id == proposal_id,
            ProposalLineItem.tenant_id == tenant_id,
            ProposalLineItem.is_active.is_(True),
        )
        .order_by(ProposalLineItem.created_at)
    )

    return _proposal_response(proposal, items_result.scalars().all())

@router.post("/{proposal_id}/pdf")
async def generate_proposal_document(
    proposal_id: UUID,
    current_user: dict[str, Any] = write_dependency,
    db: AsyncSession = db_dependency,
):
    tenant_id = UUID(current_user["tenant_id"])

    result = await db.execute(
        select(Proposal).where(
            Proposal.id == proposal_id,
            Proposal.tenant_id == tenant_id,
        )
    )
    proposal = result.scalar_one_or_none()

    if proposal is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Proposal not found",
        )

    customer_result = await db.execute(
        select(Customer).where(
            Customer.id == proposal.customer_id,
            Customer.tenant_id == tenant_id,
        )
    )
    customer = customer_result.scalar_one_or_none()

    site_result = await db.execute(
        select(Site).where(
            Site.id == proposal.site_id,
            Site.customer_id == proposal.customer_id,
            Site.tenant_id == tenant_id,
        )
    )
    site = site_result.scalar_one_or_none()

    if customer is None or site is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Proposal customer or site not found",
        )

    tenant = await _get_tenant(db, tenant_id)

    items_result = await db.execute(
        select(ProposalLineItem)
        .where(
            ProposalLineItem.proposal_id == proposal_id,
            ProposalLineItem.tenant_id == tenant_id,
            ProposalLineItem.is_active.is_(True),
        )
        .order_by(ProposalLineItem.created_at)
    )
    line_items = list(items_result.scalars().all())

    if not line_items:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot generate a PDF without proposal line items",
        )

    try:
        s3_key, download_url = generate_proposal_pdf(
            proposal=proposal,
            line_items=line_items,
            tenant=tenant,
            customer=customer,
            site=site,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Proposal PDF generation failed",
        ) from exc

    proposal.pdf_s3_key = s3_key
    await db.commit()

    return {
        "proposal_id": str(proposal.id),
        "pdf_s3_key": s3_key,
        "download_url": download_url,
        "expires_in_seconds": 3600,
    }
from datetime import UTC, date, datetime, time
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import require_role
from app.models.customer import Customer
from app.models.lead import Lead, LeadActivity
from app.models.site import Site
from app.models.user import User
from app.modules.leads.lead_service import (
    add_lead_activity,
    find_duplicate_leads,
    generate_lead_reference,
    validate_status_transition,
)
from app.schemas.customer import (
    CustomerResponse,
    LeadConversionRequest,
    LeadConversionResponse,
    SiteResponse,
)
from app.schemas.lead import (
    DuplicateCheckResponse,
    DuplicateLeadMatch,
    LeadActivityResponse,
    LeadCreate,
    LeadFollowUpUpdate,
    LeadNoteCreate,
    LeadOwnerUpdate,
    LeadResponse,
    LeadStatusUpdate,
)
from app.schemas.user import UserResponse

router = APIRouter(prefix="/api/v1/leads", tags=["Lead Management"])

read_dependency = Depends(require_role("tenant_admin", "sales", "read_only"))
write_dependency = Depends(require_role("tenant_admin", "sales"))
db_dependency = Depends(get_db)


async def _get_actor(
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
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Active user account not found",
        )

    return actor


async def _get_lead(
    db: AsyncSession,
    lead_id: UUID,
    tenant_id: UUID,
) -> Lead:
    result = await db.execute(
        select(Lead).where(
            Lead.id == lead_id,
            Lead.tenant_id == tenant_id,
        )
    )
    lead = result.scalar_one_or_none()

    if lead is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lead not found",
        )

    return lead


async def _get_active_owner(
    db: AsyncSession,
    owner_user_id: UUID,
    tenant_id: UUID,
) -> User:
    result = await db.execute(
        select(User).where(
            User.id == owner_user_id,
            User.tenant_id == tenant_id,
            User.is_active.is_(True),
        )
    )
    owner = result.scalar_one_or_none()

    if owner is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Lead owner must be an active user in this tenant",
        )

    return owner


@router.get("/", response_model=list[LeadResponse])
async def list_leads(
    status_filter: str | None = Query(default=None, alias="status"),
    owner_user_id: UUID | None = None,
    source: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    search: str | None = None,
    current_user: dict[str, Any] = read_dependency,
    db: AsyncSession = db_dependency,
):
    tenant_id = UUID(current_user["tenant_id"])

    if date_from and date_to and date_from > date_to:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="date_from cannot be later than date_to",
        )

    query = select(Lead).where(Lead.tenant_id == tenant_id)

    if status_filter:
        query = query.where(Lead.status == status_filter)

    if owner_user_id:
        query = query.where(Lead.owner_user_id == owner_user_id)

    if source:
        query = query.where(Lead.lead_source == source)

    if date_from:
        start = datetime.combine(date_from, time.min, tzinfo=UTC)
        query = query.where(Lead.created_at >= start)

    if date_to:
        end = datetime.combine(date_to, time.max, tzinfo=UTC)
        query = query.where(Lead.created_at <= end)

    if search:
        term = f"%{search.strip()}%"
        query = query.where(
            or_(
                Lead.customer_name.ilike(term),
                Lead.email.ilike(term),
                Lead.phone.ilike(term),
            )
        )

    query = query.order_by(Lead.created_at.desc())

    result = await db.execute(query)
    return list(result.scalars().all())


@router.get("/duplicates", response_model=DuplicateCheckResponse)
async def check_duplicate_leads(
    email: str | None = None,
    phone: str | None = None,
    current_user: dict[str, Any] = read_dependency,
    db: AsyncSession = db_dependency,
):
    tenant_id = UUID(current_user["tenant_id"])

    matches = await find_duplicate_leads(
        db=db,
        tenant_id=tenant_id,
        email=email,
        phone=phone,
    )

    return {
        "has_duplicates": bool(matches),
        "matches": [DuplicateLeadMatch.model_validate(match) for match in matches],
    }


@router.get("/owners", response_model=list[UserResponse])
async def list_lead_owners(
    current_user: dict[str, Any] = read_dependency,
    db: AsyncSession = db_dependency,
):
    tenant_id = UUID(current_user["tenant_id"])

    result = await db.execute(
        select(User)
        .where(
            User.tenant_id == tenant_id,
            User.is_active.is_(True),
        )
        .order_by(User.email.asc())
    )

    return [
        {
            "id": str(user.id),
            "email": user.email,
            "role": user.role,
            "is_active": user.is_active,
        }
        for user in result.scalars().all()
    ]


@router.post(
    "/",
    response_model=LeadResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_lead(
    payload: LeadCreate,
    current_user: dict[str, Any] = write_dependency,
    db: AsyncSession = db_dependency,
):
    tenant_id = UUID(current_user["tenant_id"])
    actor = await _get_actor(db, current_user, tenant_id)

    owner_id = payload.owner_user_id or actor.id
    await _get_active_owner(db, owner_id, tenant_id)

    lead = Lead(
        tenant_id=tenant_id,
        reference=await generate_lead_reference(db, tenant_id),
        customer_name=payload.customer_name.strip(),
        email=str(payload.email).strip().lower() if payload.email else None,
        phone=payload.phone.strip() if payload.phone else None,
        location=payload.location.strip(),
        customer_type=payload.customer_type.strip(),
        lead_source=payload.lead_source.strip(),
        requirement_summary=payload.requirement_summary.strip(),
        status="New",
        owner_user_id=owner_id,
        follow_up_date=payload.follow_up_date,
    )

    db.add(lead)

    try:
        await db.flush()

        add_lead_activity(
            db,
            tenant_id,
            lead.id,
            actor.id,
            "created",
            f"Lead {lead.reference} created",
        )

        await db.flush()
        await db.commit()

    except Exception:
        await db.rollback()
        raise

    return lead


@router.post(
    "/{lead_id}/convert",
    response_model=LeadConversionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def convert_lead(
    lead_id: UUID,
    payload: LeadConversionRequest,
    current_user: dict[str, Any] = write_dependency,
    db: AsyncSession = db_dependency,
):
    tenant_id = UUID(current_user["tenant_id"])
    result = await db.execute(
        select(Lead)
        .where(
            Lead.id == lead_id,
            Lead.tenant_id == tenant_id,
        )
        .with_for_update()
    )
    lead = result.scalar_one_or_none()

    if lead is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lead not found",
        )

    if lead.converted_customer_id is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Lead has already been converted",
        )

    if lead.status not in {"Qualified", "Won"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only Qualified or Won leads can be converted",
        )

    customer = Customer(
        tenant_id=tenant_id,
        name=payload.customer_name.strip(),
        email=str(payload.email).strip().lower() if payload.email else None,
        phone=payload.phone.strip() if payload.phone else None,
        billing_address=(
            payload.billing_address.strip()
            if payload.billing_address and payload.billing_address.strip()
            else None
        ),
    )

    try:
        db.add(customer)
        await db.flush()

        site = Site(
            tenant_id=tenant_id,
            customer_id=customer.id,
            address=payload.site_address.strip(),
            latitude=payload.latitude,
            longitude=payload.longitude,
            attributes={},
        )
        db.add(site)
        await db.flush()

        lead.converted_customer_id = customer.id
        await db.flush()

        response = LeadConversionResponse(
            customer=CustomerResponse.model_validate(customer),
            site=SiteResponse.model_validate(site),
        )
        await db.commit()
        return response

    except Exception as exc:
        await db.rollback()

        from sqlalchemy.exc import IntegrityError

        if isinstance(exc, IntegrityError):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Lead has already been converted",
            ) from exc
        raise


@router.get("/{lead_id}", response_model=LeadResponse)
async def get_lead(
    lead_id: UUID,
    current_user: dict[str, Any] = read_dependency,
    db: AsyncSession = db_dependency,
):
    return await _get_lead(
        db,
        lead_id,
        UUID(current_user["tenant_id"]),
    )


@router.patch("/{lead_id}/status", response_model=LeadResponse)
async def update_lead_status(
    lead_id: UUID,
    payload: LeadStatusUpdate,
    current_user: dict[str, Any] = write_dependency,
    db: AsyncSession = db_dependency,
):
    tenant_id = UUID(current_user["tenant_id"])
    actor = await _get_actor(db, current_user, tenant_id)
    lead = await _get_lead(db, lead_id, tenant_id)

    validate_status_transition(lead.status, payload.status)

    previous_status = lead.status
    lead.status = payload.status

    add_lead_activity(
        db,
        tenant_id,
        lead.id,
        actor.id,
        "status_changed",
        f"Status changed from {previous_status} to {payload.status}",
    )

    await db.flush()
    await db.refresh(lead)
    response = LeadResponse.model_validate(lead)
    await db.commit()
    return response


@router.patch("/{lead_id}/owner", response_model=LeadResponse)
async def update_lead_owner(
    lead_id: UUID,
    payload: LeadOwnerUpdate,
    current_user: dict[str, Any] = write_dependency,
    db: AsyncSession = db_dependency,
):
    tenant_id = UUID(current_user["tenant_id"])
    actor = await _get_actor(db, current_user, tenant_id)
    lead = await _get_lead(db, lead_id, tenant_id)

    await _get_active_owner(db, payload.owner_user_id, tenant_id)

    previous_owner = lead.owner_user_id
    lead.owner_user_id = payload.owner_user_id

    add_lead_activity(
        db,
        tenant_id,
        lead.id,
        actor.id,
        "owner_changed",
        f"Owner changed from {previous_owner} to {payload.owner_user_id}",
    )

    await db.flush()
    await db.refresh(lead)
    response = LeadResponse.model_validate(lead)
    await db.commit()
    return response


@router.patch("/{lead_id}/follow-up", response_model=LeadResponse)
async def update_lead_follow_up(
    lead_id: UUID,
    payload: LeadFollowUpUpdate,
    current_user: dict[str, Any] = write_dependency,
    db: AsyncSession = db_dependency,
):
    tenant_id = UUID(current_user["tenant_id"])
    actor = await _get_actor(db, current_user, tenant_id)
    lead = await _get_lead(db, lead_id, tenant_id)

    previous_date = lead.follow_up_date
    lead.follow_up_date = payload.follow_up_date

    add_lead_activity(
        db,
        tenant_id,
        lead.id,
        actor.id,
        "follow_up_changed",
        f"Follow-up date changed from {previous_date} to {payload.follow_up_date}",
    )

    await db.flush()
    await db.refresh(lead)
    response = LeadResponse.model_validate(lead)
    await db.commit()
    return response


@router.post(
    "/{lead_id}/notes",
    response_model=LeadActivityResponse,
    status_code=status.HTTP_201_CREATED,
)
async def add_lead_note(
    lead_id: UUID,
    payload: LeadNoteCreate,
    current_user: dict[str, Any] = write_dependency,
    db: AsyncSession = db_dependency,
):
    tenant_id = UUID(current_user["tenant_id"])
    actor = await _get_actor(db, current_user, tenant_id)
    lead = await _get_lead(db, lead_id, tenant_id)

    activity = LeadActivity(
        tenant_id=tenant_id,
        lead_id=lead.id,
        actor_user_id=actor.id,
        activity_type="note",
        description=payload.description.strip(),
    )

    db.add(activity)
    await db.flush()
    await db.refresh(activity)

    response = LeadActivityResponse.model_validate(activity)
    await db.commit()

    return response


@router.get(
    "/{lead_id}/activities",
    response_model=list[LeadActivityResponse],
)
async def list_lead_activities(
    lead_id: UUID,
    current_user: dict[str, Any] = read_dependency,
    db: AsyncSession = db_dependency,
):
    tenant_id = UUID(current_user["tenant_id"])
    await _get_lead(db, lead_id, tenant_id)

    result = await db.execute(
        select(LeadActivity)
        .where(
            LeadActivity.lead_id == lead_id,
            LeadActivity.tenant_id == tenant_id,
        )
        .order_by(LeadActivity.created_at.asc())
    )

    return list(result.scalars().all())

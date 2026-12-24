from datetime import UTC, datetime
from uuid import UUID, uuid4

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.lead import Lead, LeadActivity, LeadReferenceCounter

STATUS_FLOW = {
    "New": "Contacted",
    "Contacted": "Qualified",
    "Qualified": "Site Survey Scheduled",
    "Site Survey Scheduled": "Proposal Sent",
    "Proposal Sent": ("Won", "Lost"),
    "Won": None,
    "Lost": None,
}


async def generate_lead_reference(
    db: AsyncSession,
    tenant_id: UUID,
) -> str:
    year = datetime.now(UTC).year
    counter = LeadReferenceCounter.__table__

    statement = (
        insert(LeadReferenceCounter)
        .values(
            id=uuid4(),
            tenant_id=tenant_id,
            year=year,
            last_number=1,
        )
        .on_conflict_do_update(
            constraint="uq_lead_reference_counter_tenant_year",
            set_={"last_number": counter.c.last_number + 1},
        )
        .returning(counter.c.last_number)
    )

    result = await db.execute(statement)
    number = result.scalar_one()

    return f"LD-{year}-{number:05d}"


async def find_duplicate_leads(
    db: AsyncSession,
    tenant_id: UUID,
    email: str | None,
    phone: str | None,
) -> list[Lead]:
    conditions = []

    if email:
        conditions.append(func.lower(Lead.email) == email.strip().lower())

    if phone:
        conditions.append(Lead.phone == phone.strip())

    if not conditions:
        return []

    result = await db.execute(
        select(Lead)
        .where(
            Lead.tenant_id == tenant_id,
            or_(*conditions),
        )
        .order_by(Lead.created_at.desc())
    )

    return list(result.scalars().all())


def validate_status_transition(
    current_status: str,
    new_status: str,
) -> None:
    allowed = STATUS_FLOW.get(current_status)

    if allowed is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Lead cannot move from terminal status '{current_status}'",
        )

    valid = (
        new_status == allowed
        if isinstance(allowed, str)
        else new_status in allowed
    )

    if not valid:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Invalid status transition from '{current_status}' "
                f"to '{new_status}'"
            ),
        )


def add_lead_activity(
    db: AsyncSession,
    tenant_id: UUID,
    lead_id: UUID,
    actor_user_id: UUID,
    activity_type: str,
    description: str,
) -> None:
    db.add(
        LeadActivity(
            tenant_id=tenant_id,
            lead_id=lead_id,
            actor_user_id=actor_user_id,
            activity_type=activity_type,
            description=description,
        )
    )

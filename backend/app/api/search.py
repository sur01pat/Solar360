from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import require_role
from app.models.customer import Customer
from app.models.inventory import Material
from app.models.lead import Lead
from app.models.project import Project

router = APIRouter(prefix="/api/v1/search", tags=["Global Search"])

ALLOWED_ROLES = (
    "tenant_admin",
    "sales",
    "project_manager",
    "read_only",
)

current_user_dependency = Depends(require_role(*ALLOWED_ROLES))
db_dependency = Depends(get_db)


async def search_model(
    db: AsyncSession,
    model: Any,
    tenant_id: UUID,
    query: str,
    title_expression: Any,
    description_expression: Any,
    search_columns: list[Any],
    url_prefix: str,
    limit: int,
) -> list[dict[str, Any]]:
    document = func.to_tsvector(
        "simple",
        func.concat_ws(" ", *search_columns),
    )
    search_query = func.websearch_to_tsquery("simple", query)
    rank = func.ts_rank(document, search_query)

    statement = (
        select(
            model.id,
            title_expression.label("title"),
            description_expression.label("description"),
            rank.label("rank"),
        )
        .where(
            model.tenant_id == tenant_id,
            document.op("@@")(search_query),
        )
        .order_by(rank.desc(), title_expression.asc())
        .limit(limit)
    )

    rows = (await db.execute(statement)).all()

    return [
        {
            "type": model.__tablename__.removesuffix("s"),
            "id": str(row.id),
            "title": str(row.title),
            "description": str(row.description or ""),
            "url": f"{url_prefix}/{row.id}",
            "_rank": float(row.rank),
        }
        for row in rows
    ]


@router.get("")
async def global_search(
    q: str = Query(min_length=2, max_length=150),
    limit: int = Query(default=20, ge=1, le=20),
    current_user: dict[str, Any] = current_user_dependency,
    db: AsyncSession = db_dependency,
) -> dict[str, Any]:
    query = q.strip()
    if len(query) < 2:
        raise HTTPException(
            status_code=422,
            detail="Search query must contain at least 2 characters",
        )

    tenant_id = UUID(current_user["tenant_id"])
    role = current_user["role"]
    results: list[dict[str, Any]] = []

    # Leads and customers are available to tenant admins, Sales
    # and read-only users under the existing API permissions.
    if role in ("tenant_admin", "sales", "read_only"):
        results.extend(
            await search_model(
                db, Lead, tenant_id, query,
                Lead.customer_name,
                Lead.requirement_summary,
                [
                    Lead.reference,
                    Lead.customer_name,
                    Lead.email,
                    Lead.phone,
                    Lead.location,
                    Lead.requirement_summary,
                ],
                "/leads",
                limit,
            )
        )

        results.extend(
            await search_model(
                db, Customer, tenant_id, query,
                Customer.name,
                Customer.billing_address,
                [
                    Customer.name,
                    Customer.email,
                    Customer.phone,
                    Customer.billing_address,
                ],
                "/customers",
                limit,
            )
        )

    # Existing project read permissions are tenant-wide.
    results.extend(
        await search_model(
            db, Project, tenant_id, query,
            Project.name,
            Project.description,
            [
                Project.project_number,
                Project.name,
                Project.description,
            ],
            "/projects",
            limit,
        )
    )

    # Match the current inventory view-role policy.
    results.extend(
        await search_model(
            db, Material, tenant_id, query,
            Material.name,
            Material.description,
            [
                Material.sku,
                Material.name,
                Material.category,
                Material.make,
                Material.model,
                Material.description,
            ],
            "/inventory/materials",
            limit,
        )
    )

    results.sort(key=lambda item: item["_rank"], reverse=True)

    for item in results:
        item.pop("_rank", None)

    return {
        "query": query,
        "total": len(results[:limit]),
        "results": results[:limit],
    }

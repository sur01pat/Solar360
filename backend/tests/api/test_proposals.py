
import asyncio
from uuid import UUID, uuid4

import pytest
from fastapi import Request
from fastapi.testclient import TestClient
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.api import proposals
from app.core import database
from app.core.config import settings
from app.main import app
from app.models.customer import Customer
from app.models.proposal import Proposal, ProposalLineItem
from app.models.site import Site
from app.models.tenant import Tenant


@pytest.fixture
def database_sessions(monkeypatch):
    app_engine = create_async_engine(
        settings.database_url_app,
        poolclass=NullPool,
    )
    admin_engine = create_async_engine(
        settings.database_url_admin,
        poolclass=NullPool,
    )

    app_sessions = async_sessionmaker(
        app_engine,
        expire_on_commit=False,
    )
    admin_sessions = async_sessionmaker(
        admin_engine,
        expire_on_commit=False,
    )

    monkeypatch.setattr(database, "AppSessionLocal", app_sessions)

    yield admin_sessions

    asyncio.run(app_engine.dispose())
    asyncio.run(admin_engine.dispose())


@pytest.fixture
def tenant_context(database_sessions):
    tenant_id = uuid4()
    customer_id = uuid4()
    site_id = uuid4()
    tax_rate_id = uuid4()
    inactive_tax_rate_id = uuid4()

    foreign_tenant_id = uuid4()
    foreign_customer_id = uuid4()
    foreign_site_id = uuid4()

    async def create_records():
        async with database_sessions() as session:
            tenant = Tenant(
                id=tenant_id,
                name="Proposal Test Tenant",
                slug=f"proposal-test-{tenant_id.hex[:12]}",
                status="active",
                plan="test",
                settings={
                    "proposal": {
                        "tax_rates": [
                            {
                                "id": str(tax_rate_id),
                                "name": "Test Tax",
                                "percentage": 5,
                                "is_active": True,
                            },
                            {
                                "id": str(inactive_tax_rate_id),
                                "name": "Inactive Tax",
                                "percentage": 18,
                                "is_active": False,
                            },
                        ]
                    }
                },
            )

            foreign_tenant = Tenant(
                id=foreign_tenant_id,
                name="Foreign Proposal Tenant",
                slug=f"foreign-proposal-{foreign_tenant_id.hex[:12]}",
                status="active",
                plan="test",
                settings={},
            )

            customer = Customer(
                id=customer_id,
                tenant_id=tenant_id,
                name="Green Valley Residency",
                email="customer@example.com",
                phone="9876543210",
                billing_address=None,
            )

            site = Site(
                id=site_id,
                tenant_id=tenant_id,
                customer_id=customer_id,
                address="Electronic City, Bengaluru",
                latitude=12.845891,
                longitude=77.685230,
                attributes={},
            )

            foreign_customer = Customer(
                id=foreign_customer_id,
                tenant_id=foreign_tenant_id,
                name="Foreign Customer",
                email="foreign@example.com",
                phone="9999999999",
                billing_address=None,
            )

            foreign_site = Site(
                id=foreign_site_id,
                tenant_id=foreign_tenant_id,
                customer_id=foreign_customer_id,
                address="Foreign Site",
                attributes={},
            )

            # Insert tenants first to satisfy customer foreign keys.
            session.add_all([tenant, foreign_tenant])
            await session.flush()

            # Insert customers before their dependent site records.
            session.add_all([customer, foreign_customer])
            await session.flush()

            session.add_all([site, foreign_site])
            await session.commit()

    asyncio.run(create_records())

    yield {
        "tenant_id": tenant_id,
        "customer_id": customer_id,
        "site_id": site_id,
        "tax_rate_id": tax_rate_id,
        "inactive_tax_rate_id": inactive_tax_rate_id,
        "foreign_tenant_id": foreign_tenant_id,
        "foreign_customer_id": foreign_customer_id,
        "foreign_site_id": foreign_site_id,
    }

    async def cleanup():
        async with database_sessions() as session:
            await session.execute(
                delete(ProposalLineItem).where(
                    ProposalLineItem.tenant_id.in_(
                        [tenant_id, foreign_tenant_id]
                    )
                )
            )
            await session.execute(
                delete(Proposal).where(
                    Proposal.tenant_id.in_(
                        [tenant_id, foreign_tenant_id]
                    )
                )
            )
            await session.execute(
                delete(Site).where(
                    Site.tenant_id.in_(
                        [tenant_id, foreign_tenant_id]
                    )
                )
            )
            await session.execute(
                delete(Customer).where(
                    Customer.tenant_id.in_(
                        [tenant_id, foreign_tenant_id]
                    )
                )
            )
            await session.execute(
                delete(Tenant).where(
                    Tenant.id.in_([tenant_id, foreign_tenant_id])
                )
            )
            await session.commit()

    asyncio.run(cleanup())


@pytest.fixture
def client(tenant_context):
    original_overrides = app.dependency_overrides.copy()

    def allow_proposal_access(request: Request):
        request.state.tenant_id = str(tenant_context["tenant_id"])
        return {
            "tenant_id": str(tenant_context["tenant_id"]),
            "role": "tenant_admin",
        }

    app.dependency_overrides[
        proposals.read_dependency.dependency
    ] = allow_proposal_access

    app.dependency_overrides[
        proposals.write_dependency.dependency
    ] = allow_proposal_access

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()
    app.dependency_overrides.update(original_overrides)


def proposal_payload(tenant_context):
    return {
        "customer_id": str(tenant_context["customer_id"]),
        "site_id": str(tenant_context["site_id"]),
        "line_items": [
            {
                "description": "Solar modules",
                "make_model": "Module X",
                "quantity": "2",
                "unit": "panel",
                "unit_price": "10000.00",
                "discount_percentage": "10.00",
                "tax_rate_id": str(tenant_context["tax_rate_id"]),
            }
        ],
    }


def test_create_proposal_calculates_totals_and_snapshots_tax(
    client,
    tenant_context,
):
    response = client.post(
        "/api/v1/proposals/",
        json=proposal_payload(tenant_context),
    )

    assert response.status_code == 201, response.text

    proposal = response.json()

    assert proposal["status"] == "draft"
    assert proposal["version"] == 1
    assert proposal["currency"] == "INR"

    assert float(proposal["subtotal"]) == 20000.00
    assert float(proposal["discount_total"]) == 2000.00
    assert float(proposal["tax_total"]) == 900.00
    assert float(proposal["grand_total"]) == 18900.00

    assert len(proposal["line_items"]) == 1

    line_item = proposal["line_items"][0]

    assert line_item["description"] == "Solar modules"
    assert line_item["tax_rate_name"] == "Test Tax"
    assert float(line_item["tax_percentage"]) == 5.00
    assert float(line_item["gross_amount"]) == 20000.00
    assert float(line_item["discount_amount"]) == 2000.00
    assert float(line_item["taxable_amount"]) == 18000.00
    assert float(line_item["tax_amount"]) == 900.00
    assert float(line_item["line_total"]) == 18900.00


def test_inactive_tax_rate_is_rejected(
    client,
    tenant_context,
):
    payload = proposal_payload(tenant_context)
    payload["line_items"][0]["tax_rate_id"] = str(
        tenant_context["inactive_tax_rate_id"]
    )

    response = client.post(
        "/api/v1/proposals/",
        json=payload,
    )

    assert response.status_code == 422


def test_foreign_customer_is_rejected(
    client,
    tenant_context,
):
    payload = proposal_payload(tenant_context)
    payload["customer_id"] = str(
        tenant_context["foreign_customer_id"]
    )
    payload["site_id"] = str(
        tenant_context["foreign_site_id"]
    )

    response = client.post(
        "/api/v1/proposals/",
        json=payload,
    )

    assert response.status_code == 404


def test_customer_and_site_must_match(
    client,
    tenant_context,
):
    payload = proposal_payload(tenant_context)
    payload["site_id"] = str(
        tenant_context["foreign_site_id"]
    )

    response = client.post(
        "/api/v1/proposals/",
        json=payload,
    )

    assert response.status_code == 404


def test_proposal_list_and_detail(
    client,
    tenant_context,
):
    create_response = client.post(
        "/api/v1/proposals/",
        json=proposal_payload(tenant_context),
    )

    assert create_response.status_code == 201, create_response.text
    proposal_id = create_response.json()["id"]

    list_response = client.get("/api/v1/proposals/")

    assert list_response.status_code == 200
    assert len(list_response.json()) >= 1
    assert any(
        item["id"] == proposal_id
        for item in list_response.json()
    )

    detail_response = client.get(
        f"/api/v1/proposals/{proposal_id}"
    )

    assert detail_response.status_code == 200
    assert detail_response.json()["id"] == proposal_id
    assert len(detail_response.json()["line_items"]) == 1


def test_draft_update_soft_removes_line_items(
    client,
    tenant_context,
    database_sessions,
):
    create_response = client.post(
        "/api/v1/proposals/",
        json=proposal_payload(tenant_context),
    )
    assert create_response.status_code == 201, create_response.text

    proposal = create_response.json()
    proposal_id = proposal["id"]
    line_item_id = proposal["line_items"][0]["id"]

    update_response = client.put(
        f"/api/v1/proposals/{proposal_id}/draft",
        json={"line_items": []},
    )

    assert update_response.status_code == 200, update_response.text
    updated = update_response.json()

    assert updated["line_items"] == []
    assert float(updated["subtotal"]) == 0.00
    assert float(updated["discount_total"]) == 0.00
    assert float(updated["tax_total"]) == 0.00
    assert float(updated["grand_total"]) == 0.00

    async def verify_retained_record():
        async with database_sessions() as session:
            result = await session.execute(
                select(ProposalLineItem).where(
                    ProposalLineItem.id == UUID(line_item_id)
                )
            )
            item = result.scalar_one()
            assert item.is_active is False

    asyncio.run(verify_retained_record())


def test_draft_update_recalculates_pricing(
    client,
    tenant_context,
):
    create_response = client.post(
        "/api/v1/proposals/",
        json=proposal_payload(tenant_context),
    )
    assert create_response.status_code == 201, create_response.text

    original = create_response.json()
    original_item_id = original["line_items"][0]["id"]

    payload = proposal_payload(tenant_context)
    payload["line_items"][0].update({
        "quantity": "3",
        "unit_price": "12000.00",
        "discount_percentage": "5.00",
    })

    response = client.put(
        f"/api/v1/proposals/{original['id']}/draft",
        json={"line_items": payload["line_items"]},
    )

    assert response.status_code == 200, response.text
    updated = response.json()

    assert float(updated["subtotal"]) == 36000.00
    assert float(updated["discount_total"]) == 1800.00
    assert float(updated["tax_total"]) == 1710.00
    assert float(updated["grand_total"]) == 35910.00

    assert len(updated["line_items"]) == 1
    assert updated["line_items"][0]["id"] != original_item_id
    assert float(updated["line_items"][0]["tax_percentage"]) == 5.00


def test_issue_proposal_sets_dates_and_locks_version(
    client,
    tenant_context,
):
    create_response = client.post(
        "/api/v1/proposals/",
        json=proposal_payload(tenant_context),
    )
    assert create_response.status_code == 201, create_response.text

    proposal_id = create_response.json()["id"]

    issue_response = client.post(
        f"/api/v1/proposals/{proposal_id}/issue",
        json={"validity_date": "2099-12-31"},
    )

    assert issue_response.status_code == 200, issue_response.text
    issued = issue_response.json()

    from datetime import date

    assert issued["status"] == "issued"
    assert issued["issue_date"] == date.today().isoformat()
    assert issued["validity_date"] == "2099-12-31"
    assert issued["is_locked"] is True


def test_issued_proposal_cannot_be_edited_or_issued_again(
    client,
    tenant_context,
):
    create_response = client.post(
        "/api/v1/proposals/",
        json=proposal_payload(tenant_context),
    )
    assert create_response.status_code == 201, create_response.text

    proposal_id = create_response.json()["id"]

    issue_response = client.post(
        f"/api/v1/proposals/{proposal_id}/issue",
        json={"validity_date": "2099-12-31"},
    )
    assert issue_response.status_code == 200, issue_response.text

    edit_response = client.put(
        f"/api/v1/proposals/{proposal_id}/draft",
        json={"line_items": []},
    )
    assert edit_response.status_code == 409

    repeat_issue_response = client.post(
        f"/api/v1/proposals/{proposal_id}/issue",
        json={"validity_date": "2099-12-31"},
    )
    assert repeat_issue_response.status_code == 409


def test_proposal_issue_rejects_past_validity_date(
    client,
    tenant_context,
):
    create_response = client.post(
        "/api/v1/proposals/",
        json=proposal_payload(tenant_context),
    )
    assert create_response.status_code == 201, create_response.text

    proposal_id = create_response.json()["id"]

    response = client.post(
        f"/api/v1/proposals/{proposal_id}/issue",
        json={"validity_date": "2000-01-01"},
    )

    assert response.status_code == 422

    detail_response = client.get(
        f"/api/v1/proposals/{proposal_id}"
    )
    assert detail_response.status_code == 200
    assert detail_response.json()["status"] == "draft"
    assert detail_response.json()["is_locked"] is False


def test_revision_clones_issued_proposal_and_preserves_previous_version(
    client,
    tenant_context,
):
    create_response = client.post(
        "/api/v1/proposals/",
        json=proposal_payload(tenant_context),
    )
    assert create_response.status_code == 201, create_response.text
    original = create_response.json()

    issue_response = client.post(
        f"/api/v1/proposals/{original['id']}/issue",
        json={"validity_date": "2099-12-31"},
    )
    assert issue_response.status_code == 200, issue_response.text
    issued = issue_response.json()

    revision_response = client.post(
        f"/api/v1/proposals/{original['id']}/revise"
    )
    assert revision_response.status_code == 201, revision_response.text
    revised = revision_response.json()

    assert revised["id"] != issued["id"]
    assert revised["previous_version_id"] == issued["id"]
    assert revised["version"] == 2
    assert revised["status"] == "draft"
    assert revised["is_locked"] is False
    assert revised["issue_date"] is None
    assert revised["validity_date"] is None

    assert revised["customer_id"] == issued["customer_id"]
    assert revised["site_id"] == issued["site_id"]
    assert revised["lead_id"] == issued["lead_id"]
    assert revised["currency"] == issued["currency"]

    for total in (
        "subtotal",
        "discount_total",
        "tax_total",
        "grand_total",
    ):
        assert revised[total] == issued[total]

    assert len(revised["line_items"]) == len(issued["line_items"])

    for old_item, new_item in zip(
        issued["line_items"],
        revised["line_items"],
        strict=True,
    ):
        assert new_item["id"] != old_item["id"]
        for field in (
            "description",
            "make_model",
            "quantity",
            "unit",
            "unit_price",
            "discount_percentage",
            "tax_rate_id",
            "tax_rate_name",
            "tax_percentage",
            "gross_amount",
            "discount_amount",
            "taxable_amount",
            "tax_amount",
            "line_total",
        ):
            assert new_item[field] == old_item[field]

    previous_response = client.get(
        f"/api/v1/proposals/{issued['id']}"
    )
    assert previous_response.status_code == 200
    previous = previous_response.json()
    assert previous["status"] == "issued"
    assert previous["is_locked"] is True
    assert previous["issue_date"] == issued["issue_date"]
    assert previous["validity_date"] == issued["validity_date"]


def test_proposal_version_cannot_be_revised_twice(
    client,
    tenant_context,
):
    create_response = client.post(
        "/api/v1/proposals/",
        json=proposal_payload(tenant_context),
    )
    assert create_response.status_code == 201, create_response.text
    proposal_id = create_response.json()["id"]

    issue_response = client.post(
        f"/api/v1/proposals/{proposal_id}/issue",
        json={"validity_date": "2099-12-31"},
    )
    assert issue_response.status_code == 200, issue_response.text

    first_revision = client.post(
        f"/api/v1/proposals/{proposal_id}/revise"
    )
    assert first_revision.status_code == 201, first_revision.text

    second_revision = client.post(
        f"/api/v1/proposals/{proposal_id}/revise"
    )
    assert second_revision.status_code == 409


def test_accept_proposal_records_decision_and_locks_permanently(
    client,
    tenant_context,
):
    create_response = client.post(
        "/api/v1/proposals/",
        json=proposal_payload(tenant_context),
    )
    assert create_response.status_code == 201, create_response.text
    proposal_id = create_response.json()["id"]

    issue_response = client.post(
        f"/api/v1/proposals/{proposal_id}/issue",
        json={"validity_date": "2099-12-31"},
    )
    assert issue_response.status_code == 200, issue_response.text

    decision_response = client.post(
        f"/api/v1/proposals/{proposal_id}/decision",
        json={
            "decision": "accepted",
            "customer_comments": "Proposal approved.",
        },
    )
    assert decision_response.status_code == 200, decision_response.text

    accepted = decision_response.json()
    assert accepted["status"] == "accepted"
    assert accepted["customer_comments"] == "Proposal approved."
    assert accepted["is_locked"] is True

    edit_response = client.put(
        f"/api/v1/proposals/{proposal_id}/draft",
        json={"line_items": []},
    )
    assert edit_response.status_code == 409

    revision_response = client.post(
        f"/api/v1/proposals/{proposal_id}/revise"
    )
    assert revision_response.status_code == 409


def test_reject_proposal_records_customer_comments(
    client,
    tenant_context,
):
    create_response = client.post(
        "/api/v1/proposals/",
        json=proposal_payload(tenant_context),
    )
    assert create_response.status_code == 201, create_response.text
    proposal_id = create_response.json()["id"]

    issue_response = client.post(
        f"/api/v1/proposals/{proposal_id}/issue",
        json={"validity_date": "2099-12-31"},
    )
    assert issue_response.status_code == 200, issue_response.text

    decision_response = client.post(
        f"/api/v1/proposals/{proposal_id}/decision",
        json={
            "decision": "rejected",
            "customer_comments": "Please reconsider the pricing.",
        },
    )
    assert decision_response.status_code == 200, decision_response.text

    rejected = decision_response.json()
    assert rejected["status"] == "rejected"
    assert rejected["customer_comments"] == "Please reconsider the pricing."
    assert rejected["is_locked"] is True


def test_proposal_decision_cannot_be_recorded_twice(
    client,
    tenant_context,
):
    create_response = client.post(
        "/api/v1/proposals/",
        json=proposal_payload(tenant_context),
    )
    assert create_response.status_code == 201, create_response.text
    proposal_id = create_response.json()["id"]

    issue_response = client.post(
        f"/api/v1/proposals/{proposal_id}/issue",
        json={"validity_date": "2099-12-31"},
    )
    assert issue_response.status_code == 200, issue_response.text

    first_decision = client.post(
        f"/api/v1/proposals/{proposal_id}/decision",
        json={"decision": "accepted"},
    )
    assert first_decision.status_code == 200, first_decision.text

    second_decision = client.post(
        f"/api/v1/proposals/{proposal_id}/decision",
        json={"decision": "rejected"},
    )
    assert second_decision.status_code == 409


def test_generate_proposal_pdf_returns_download_url(
    client,
    tenant_context,
    monkeypatch,
):
    generated = {}

    def mock_generate_proposal_pdf(
        proposal,
        line_items,
        tenant,
        customer,
        site,
    ):
        generated["proposal"] = proposal
        generated["line_items"] = line_items
        generated["tenant"] = tenant
        generated["customer"] = customer
        generated["site"] = site
        return (
            f"tenants/{tenant_context['tenant_id']}/proposals/test/v1.pdf",
            "https://example.com/proposal.pdf?signature=test",
        )

    monkeypatch.setattr(
        proposals,
        "generate_proposal_pdf",
        mock_generate_proposal_pdf,
    )

    create_response = client.post(
        "/api/v1/proposals/",
        json=proposal_payload(tenant_context),
    )
    assert create_response.status_code == 201, create_response.text

    proposal_id = create_response.json()["id"]

    response = client.post(
        f"/api/v1/proposals/{proposal_id}/pdf"
    )

    assert response.status_code == 200, response.text
    result = response.json()

    assert result["proposal_id"] == proposal_id
    assert result["pdf_s3_key"].endswith("/v1.pdf")
    assert result["download_url"].startswith("https://example.com/")
    assert result["expires_in_seconds"] == 3600
    assert generated["customer"].name == "Green Valley Residency"
    assert generated["site"].address == "Electronic City, Bengaluru"
    assert len(generated["line_items"]) == 1


def test_generate_pdf_for_missing_proposal_returns_404(
    client,
):
    response = client.post(
        f"/api/v1/proposals/{uuid4()}/pdf"
    )

    assert response.status_code == 404


def test_proposal_pdf_generation_failure_returns_500(
    client,
    tenant_context,
    monkeypatch,
):
    def mock_generate_proposal_pdf(
        proposal,
        line_items,
        tenant,
        customer,
        site,
    ):
        raise RuntimeError("S3 upload failed")

    monkeypatch.setattr(
        proposals,
        "generate_proposal_pdf",
        mock_generate_proposal_pdf,
    )

    create_response = client.post(
        "/api/v1/proposals/",
        json=proposal_payload(tenant_context),
    )
    assert create_response.status_code == 201, create_response.text

    proposal_id = create_response.json()["id"]

    response = client.post(
        f"/api/v1/proposals/{proposal_id}/pdf"
    )

    assert response.status_code == 500
    assert response.json()["detail"] == "Proposal PDF generation failed"


def test_list_tax_rates(client, tenant_context):
    response = client.get("/api/v1/proposals/tax-rates")

    assert response.status_code == 200, response.text
    rates = response.json()

    assert len(rates) == 2
    assert any(rate["name"] == "Test Tax" for rate in rates)


def test_create_tax_rate(client):
    response = client.post(
        "/api/v1/proposals/tax-rates",
        json={
            "name": "Installation Tax",
            "percentage": "12.50",
        },
    )

    assert response.status_code == 201, response.text
    rate = response.json()

    assert rate["name"] == "Installation Tax"
    assert float(rate["percentage"]) == 12.50
    assert rate["is_active"] is True
    assert rate["id"]


def test_update_and_deactivate_tax_rate(client, tenant_context):
    tax_rate_id = str(tenant_context["tax_rate_id"])

    update_response = client.patch(
        f"/api/v1/proposals/tax-rates/{tax_rate_id}",
        json={
            "name": "Updated Tax",
            "percentage": "8.00",
        },
    )

    assert update_response.status_code == 200, update_response.text
    updated = update_response.json()
    assert updated["name"] == "Updated Tax"
    assert float(updated["percentage"]) == 8.00
    assert updated["is_active"] is True

    deactivate_response = client.patch(
        f"/api/v1/proposals/tax-rates/{tax_rate_id}",
        json={"is_active": False},
    )

    assert deactivate_response.status_code == 200
    assert deactivate_response.json()["is_active"] is False

    list_response = client.get("/api/v1/proposals/tax-rates")
    assert list_response.status_code == 200

    historical_rate = next(
        rate for rate in list_response.json()
        if rate["id"] == tax_rate_id
    )
    assert historical_rate["is_active"] is False
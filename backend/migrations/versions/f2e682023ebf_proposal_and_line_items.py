
"""proposal_and_line_items

Revision ID: f2e682023ebf
Revises: 6b5f2418d843
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "f2e682023ebf"
down_revision: str | Sequence[str] | None = "6b5f2418d843"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "proposals",
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("customer_id", sa.Uuid(), nullable=False),
        sa.Column("site_id", sa.Uuid(), nullable=False),
        sa.Column("lead_id", sa.Uuid(), nullable=True),
        sa.Column("previous_version_id", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("issue_date", sa.Date(), nullable=True),
        sa.Column("validity_date", sa.Date(), nullable=True),
        sa.Column("subtotal", sa.Numeric(14, 2), nullable=False),
        sa.Column("discount_total", sa.Numeric(14, 2), nullable=False),
        sa.Column("tax_total", sa.Numeric(14, 2), nullable=False),
        sa.Column("grand_total", sa.Numeric(14, 2), nullable=False),
        sa.Column("is_locked", sa.Boolean(), nullable=False),
        sa.Column("pdf_s3_key", sa.Text(), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"]),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"]),
        sa.ForeignKeyConstraint(["site_id"], ["sites.id"]),
        sa.ForeignKeyConstraint(["lead_id"], ["leads.id"]),
        sa.ForeignKeyConstraint(
            ["previous_version_id"], ["proposals.id"]
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_proposals_tenant_id", "proposals", ["tenant_id"]
    )
    op.create_index(
        "ix_proposals_customer_id", "proposals", ["customer_id"]
    )
    op.create_index(
        "ix_proposals_site_id", "proposals", ["site_id"]
    )

    op.create_table(
        "proposal_line_items",
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("proposal_id", sa.Uuid(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("make_model", sa.String(255), nullable=True),
        sa.Column("quantity", sa.Numeric(14, 3), nullable=False),
        sa.Column("unit", sa.String(50), nullable=False),
        sa.Column("unit_price", sa.Numeric(14, 2), nullable=False),
        sa.Column(
            "discount_percentage", sa.Numeric(5, 2), nullable=False
        ),
        sa.Column("tax_rate_id", sa.Uuid(), nullable=False),
        sa.Column("tax_rate_name", sa.String(100), nullable=False),
        sa.Column("tax_percentage", sa.Numeric(5, 2), nullable=False),
        sa.Column("gross_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("discount_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("taxable_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("tax_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("line_total", sa.Numeric(14, 2), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"]),
        sa.ForeignKeyConstraint(["proposal_id"], ["proposals.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_proposal_line_items_tenant_id",
        "proposal_line_items",
        ["tenant_id"],
    )
    op.create_index(
        "ix_proposal_line_items_proposal_id",
        "proposal_line_items",
        ["proposal_id"],
    )

    # Apply the existing tenant isolation policy.
    op.execute("SELECT enable_rls('proposals'::regclass)")
    op.execute("SELECT enable_rls('proposal_line_items'::regclass)")

    # Application role: read, create and update; no delete.
    op.execute(
        "GRANT SELECT, INSERT, UPDATE ON proposals TO app_user"
    )
    op.execute(
        "GRANT SELECT, INSERT, UPDATE ON proposal_line_items TO app_user"
    )


def downgrade() -> None:
    op.drop_index(
        "ix_proposal_line_items_proposal_id",
        table_name="proposal_line_items",
    )
    op.drop_index(
        "ix_proposal_line_items_tenant_id",
        table_name="proposal_line_items",
    )
    op.drop_table("proposal_line_items")

    op.drop_index("ix_proposals_site_id", table_name="proposals")
    op.drop_index("ix_proposals_customer_id", table_name="proposals")
    op.drop_index("ix_proposals_tenant_id", table_name="proposals")
    op.drop_table("proposals")

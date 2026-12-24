"""lead management

Revision ID: 3490f630aa36
Revises: 16f286799bfd
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "3490f630aa36"
down_revision: Union[str, Sequence[str], None] = "16f286799bfd"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "lead_reference_counters",
        sa.Column("year", sa.Integer(), nullable=False),
        sa.Column("last_number", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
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
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "tenant_id",
            "year",
            name="uq_lead_reference_counter_tenant_year",
        ),
    )
    op.create_index(
        "ix_lead_reference_counters_tenant_id",
        "lead_reference_counters",
        ["tenant_id"],
    )

    op.create_table(
        "leads",
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("reference", sa.String(30), nullable=False),
        sa.Column("customer_name", sa.String(255), nullable=False),
        sa.Column("email", sa.String(320), nullable=True),
        sa.Column("phone", sa.String(30), nullable=True),
        sa.Column("location", sa.Text(), nullable=False),
        sa.Column("customer_type", sa.String(100), nullable=False),
        sa.Column("lead_source", sa.String(100), nullable=False),
        sa.Column("requirement_summary", sa.Text(), nullable=False),
        sa.Column("status", sa.String(50), nullable=False),
        sa.Column("owner_user_id", sa.Uuid(), nullable=False),
        sa.Column("follow_up_date", sa.Date(), nullable=True),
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
        sa.ForeignKeyConstraint(["owner_user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "tenant_id",
            "reference",
            name="uq_leads_tenant_reference",
        ),
    )
    op.create_index("ix_leads_tenant_id", "leads", ["tenant_id"])

    op.create_table(
        "lead_activities",
        sa.Column("lead_id", sa.Uuid(), nullable=False),
        sa.Column("actor_user_id", sa.Uuid(), nullable=False),
        sa.Column("activity_type", sa.String(50), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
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
        sa.ForeignKeyConstraint(["lead_id"], ["leads.id"]),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_lead_activities_lead_id",
        "lead_activities",
        ["lead_id"],
    )
    op.create_index(
        "ix_lead_activities_tenant_id",
        "lead_activities",
        ["tenant_id"],
    )

    # Enforce tenant isolation.
    op.execute("SELECT enable_rls('lead_reference_counters')")
    op.execute("SELECT enable_rls('leads')")
    op.execute("SELECT enable_rls('lead_activities')")

    # Application permissions.
    op.execute(
        "GRANT SELECT, INSERT, UPDATE "
        "ON lead_reference_counters TO app_user"
    )
    op.execute(
        "GRANT SELECT, INSERT, UPDATE "
        "ON leads TO app_user"
    )
    op.execute(
        "GRANT SELECT, INSERT "
        "ON lead_activities TO app_user"
    )


def downgrade() -> None:
    op.drop_index(
        "ix_lead_activities_tenant_id",
        table_name="lead_activities",
    )
    op.drop_index(
        "ix_lead_activities_lead_id",
        table_name="lead_activities",
    )
    op.drop_table("lead_activities")

    op.drop_index("ix_leads_tenant_id", table_name="leads")
    op.drop_table("leads")

    op.drop_index(
        "ix_lead_reference_counters_tenant_id",
        table_name="lead_reference_counters",
    )
    op.drop_table("lead_reference_counters")

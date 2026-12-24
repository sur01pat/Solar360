"""customer_site_and_lead_conversion

Revision ID: 6b5f2418d843
Revises: 3490f630aa36
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "6b5f2418d843"
down_revision: Union[str, Sequence[str], None] = "3490f630aa36"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "customers",
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=True),
        sa.Column("phone", sa.String(length=30), nullable=True),
        sa.Column("billing_address", sa.Text(), nullable=True),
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
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_customers_tenant_id", "customers", ["tenant_id"])

    op.create_table(
        "sites",
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("customer_id", sa.Uuid(), nullable=False),
        sa.Column("address", sa.Text(), nullable=False),
        sa.Column("latitude", sa.Float(), nullable=True),
        sa.Column("longitude", sa.Float(), nullable=True),
        sa.Column(
            "attributes",
            sa.JSON().with_variant(
                postgresql.JSONB(astext_type=sa.Text()),
                "postgresql",
            ),
            nullable=False,
        ),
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
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"]),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_sites_customer_id", "sites", ["customer_id"])
    op.create_index("ix_sites_tenant_id", "sites", ["tenant_id"])

    op.add_column(
        "leads",
        sa.Column("converted_customer_id", sa.Uuid(), nullable=True),
    )
    op.create_unique_constraint(
        "uq_leads_converted_customer_id",
        "leads",
        ["converted_customer_id"],
    )
    op.create_foreign_key(
        "fk_leads_converted_customer_id_customers",
        "leads",
        "customers",
        ["converted_customer_id"],
        ["id"],
    )

    op.execute("SELECT enable_rls('customers')")
    op.execute("SELECT enable_rls('sites')")

    op.execute(
        "GRANT SELECT, INSERT, UPDATE ON customers TO app_user"
    )
    op.execute(
        "GRANT SELECT, INSERT, UPDATE ON sites TO app_user"
    )


def downgrade() -> None:
    op.drop_constraint(
        "fk_leads_converted_customer_id_customers",
        "leads",
        type_="foreignkey",
    )
    op.drop_constraint(
        "uq_leads_converted_customer_id",
        "leads",
        type_="unique",
    )
    op.drop_column("leads", "converted_customer_id")

    op.drop_index("ix_sites_tenant_id", table_name="sites")
    op.drop_index("ix_sites_customer_id", table_name="sites")
    op.drop_table("sites")

    op.drop_index("ix_customers_tenant_id", table_name="customers")
    op.drop_table("customers")

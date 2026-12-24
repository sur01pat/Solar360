"""restore suppliers and supplier items

Revision ID: 6b9994e35f33
Revises: 9c0b0d710958

Reconstructed from the deployed PostgreSQL schema.
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "6b9994e35f33"
down_revision: Union[str, Sequence[str], None] = "9c0b0d710958"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "suppliers",
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("contact_person", sa.String(200)),
        sa.Column("email", sa.String(255)),
        sa.Column("phone", sa.String(50)),
        sa.Column("address", sa.Text()),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True),
                  server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True),
                  server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "tenant_id", "name",
            name="suppliers_tenant_id_name_key"
        ),
    )

    op.create_index(
        "ix_suppliers_tenant_id", "suppliers", ["tenant_id"]
    )

    op.create_table(
        "supplier_items",
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("supplier_id", sa.Uuid(), nullable=False),
        sa.Column("material_id", sa.Uuid(), nullable=False),
        sa.Column("supplier_item_code", sa.String(150)),
        sa.Column("unit_price", sa.Numeric(14, 2)),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("lead_time_days", sa.Integer()),
        sa.Column("is_preferred", sa.Boolean(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True),
                  server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True),
                  server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"]),
        sa.ForeignKeyConstraint(["supplier_id"], ["suppliers.id"]),
        sa.ForeignKeyConstraint(["material_id"], ["materials.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "tenant_id", "supplier_id", "material_id",
            name="supplier_items_tenant_id_supplier_id_material_id_key"
        ),
    )

    op.create_index(
        "ix_supplier_items_tenant_id",
        "supplier_items", ["tenant_id"]
    )
    op.create_index(
        "ix_supplier_items_supplier_id",
        "supplier_items", ["supplier_id"]
    )
    op.create_index(
        "ix_supplier_items_material_id",
        "supplier_items", ["material_id"]
    )

    for table in ("suppliers", "supplier_items"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(
            f"""
            CREATE POLICY tenant_isolation ON {table}
            USING (
                tenant_id =
                current_setting('app.current_tenant_id', true)::uuid
            )
            WITH CHECK (
                tenant_id =
                current_setting('app.current_tenant_id', true)::uuid
            )
            """
        )
        op.execute(
            f"GRANT SELECT, INSERT, UPDATE ON {table} TO app_user"
        )


def downgrade() -> None:
    raise RuntimeError(
        "Forward-only migration. Do not drop supplier data."
    )

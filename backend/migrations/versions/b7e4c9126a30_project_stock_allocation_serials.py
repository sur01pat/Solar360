"""project stock allocation serial links

Revision ID: b7e4c9126a30
Revises: a41c9e72b603
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "b7e4c9126a30"
down_revision: Union[str, Sequence[str], None] = "a41c9e72b603"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_unique_constraint(
        "uq_project_stock_allocations_tenant_id_id",
        "project_stock_allocations",
        ["tenant_id", "id"],
    )
    op.create_unique_constraint(
        "uq_material_serials_tenant_id_id",
        "material_serials",
        ["tenant_id", "id"],
    )

    op.create_table(
        "project_stock_allocation_serials",
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("allocation_id", sa.Uuid(), nullable=False),
        sa.Column("material_serial_id", sa.Uuid(), nullable=False),
        sa.Column(
            "status",
            sa.String(30),
            nullable=False,
            server_default="Allocated",
        ),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"]),
        sa.ForeignKeyConstraint(
            ["tenant_id", "allocation_id"],
            ["project_stock_allocations.tenant_id",
             "project_stock_allocations.id"],
            name="fk_allocation_serials_tenant_allocation",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "material_serial_id"],
            ["material_serials.tenant_id", "material_serials.id"],
            name="fk_allocation_serials_tenant_material_serial",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint(
            "status IN ('Allocated', 'Issued', 'Released')",
            name="ck_project_stock_allocation_serials_status",
        ),
    )

    op.create_index(
        "ix_project_stock_allocation_serials_tenant_id",
        "project_stock_allocation_serials",
        ["tenant_id"],
    )
    op.create_index(
        "ix_project_stock_allocation_serials_allocation_id",
        "project_stock_allocation_serials",
        ["allocation_id"],
    )
    op.create_index(
        "ix_project_stock_allocation_serials_material_serial_id",
        "project_stock_allocation_serials",
        ["material_serial_id"],
    )
    op.create_index(
        "uq_active_project_stock_allocation_serial",
        "project_stock_allocation_serials",
        ["material_serial_id"],
        unique=True,
        postgresql_where=sa.text("status = 'Allocated'"),
    )

    op.execute(
        "SELECT enable_rls('project_stock_allocation_serials'::regclass)"
    )
    op.execute(
        "GRANT SELECT, INSERT, UPDATE "
        "ON project_stock_allocation_serials TO app_user"
    )


def downgrade() -> None:
    raise RuntimeError(
        "Forward-only migration: do not drop project allocation history."
    )

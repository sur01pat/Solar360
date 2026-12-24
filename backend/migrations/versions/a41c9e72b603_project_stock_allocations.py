"""project stock allocations

Revision ID: a41c9e72b603
Revises: 8dbd181c3975
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "a41c9e72b603"
down_revision: Union[str, Sequence[str], None] = "8dbd181c3975"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "project_stock_allocations",
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("material_id", sa.Uuid(), nullable=False),
        sa.Column("warehouse_id", sa.Uuid(), nullable=False),
        sa.Column("quantity_allocated", sa.Numeric(14, 3), nullable=False),
        sa.Column(
            "quantity_issued",
            sa.Numeric(14, 3),
            nullable=False,
            server_default="0",
        ),
        sa.Column(
            "quantity_released",
            sa.Numeric(14, 3),
            nullable=False,
            server_default="0",
        ),
        sa.Column(
            "status",
            sa.String(30),
            nullable=False,
            server_default="Active",
        ),
        sa.Column("performed_by_user_id", sa.Uuid(), nullable=False),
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
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"]),
        sa.ForeignKeyConstraint(["material_id"], ["materials.id"]),
        sa.ForeignKeyConstraint(["warehouse_id"], ["warehouses.id"]),
        sa.ForeignKeyConstraint(["performed_by_user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint(
            "quantity_allocated > 0",
            name="ck_project_stock_allocations_positive",
        ),
        sa.CheckConstraint(
            "quantity_issued >= 0 AND quantity_released >= 0 "
            "AND quantity_issued + quantity_released <= quantity_allocated",
            name="ck_project_stock_allocations_quantities",
        ),
    )

    op.create_index(
        "ix_project_stock_allocations_tenant_id",
        "project_stock_allocations",
        ["tenant_id"],
    )
    op.create_index(
        "ix_project_stock_allocations_project_id",
        "project_stock_allocations",
        ["project_id"],
    )
    op.create_index(
        "ix_project_stock_allocations_material_id",
        "project_stock_allocations",
        ["material_id"],
    )
    op.create_index(
        "ix_project_stock_allocations_warehouse_id",
        "project_stock_allocations",
        ["warehouse_id"],
    )

    op.execute(
        "SELECT enable_rls('project_stock_allocations'::regclass)"
    )
    op.execute(
        "GRANT SELECT, INSERT, UPDATE "
        "ON project_stock_allocations TO app_user"
    )


def downgrade() -> None:
    raise RuntimeError(
        "Forward-only migration: do not drop project allocation data."
    )

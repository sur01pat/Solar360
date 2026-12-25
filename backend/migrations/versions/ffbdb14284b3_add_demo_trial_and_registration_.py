"""Add demo trial and registration provisioning fields.

Revision ID: ffbdb14284b3
Revises: 6b1d347af844
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "ffbdb14284b3"
down_revision: Union[str, Sequence[str], None] = "6b1d347af844"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Demo trial period
    op.add_column(
        "tenants",
        sa.Column("trial_started_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "tenants",
        sa.Column("trial_ends_at", sa.DateTime(timezone=True), nullable=True),
    )

    # Registration-to-provisioned-account references
    op.add_column(
        "pending_registrations",
        sa.Column("tenant_id", sa.Uuid(), nullable=True),
    )
    op.add_column(
        "pending_registrations",
        sa.Column("user_id", sa.Uuid(), nullable=True),
    )
    op.add_column(
        "pending_registrations",
        sa.Column("provisioning_error", sa.String(length=1000), nullable=True),
    )

    op.create_foreign_key(
        "fk_pending_registrations_tenant_id",
        "pending_registrations",
        "tenants",
        ["tenant_id"],
        ["id"],
    )
    op.create_foreign_key(
        "fk_pending_registrations_user_id",
        "pending_registrations",
        "users",
        ["user_id"],
        ["id"],
    )


def downgrade() -> None:
    op.drop_constraint(
        "fk_pending_registrations_user_id",
        "pending_registrations",
        type_="foreignkey",
    )
    op.drop_constraint(
        "fk_pending_registrations_tenant_id",
        "pending_registrations",
        type_="foreignkey",
    )

    op.drop_column("pending_registrations", "provisioning_error")
    op.drop_column("pending_registrations", "user_id")
    op.drop_column("pending_registrations", "tenant_id")

    op.drop_column("tenants", "trial_ends_at")
    op.drop_column("tenants", "trial_started_at")

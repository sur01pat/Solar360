"""add pending registrations

Revision ID: 6b1d347af844
Revises: 5e8a1c3d9f20
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "6b1d347af844"
down_revision: Union[str, Sequence[str], None] = "5e8a1c3d9f20"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "pending_registrations",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("full_name", sa.String(length=255), nullable=False),
        sa.Column("company_name", sa.String(length=255), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("mobile", sa.String(length=20), nullable=False),
        sa.Column(
            "status",
            sa.String(length=30),
            server_default="pending",
            nullable=False,
        ),
        sa.Column("email_verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("mobile_verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("email_code_hash", sa.String(length=255), nullable=True),
        sa.Column("mobile_code_hash", sa.String(length=255), nullable=True),
        sa.Column("email_code_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("mobile_code_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("email_attempts", sa.Integer(), server_default="0", nullable=False),
        sa.Column("mobile_attempts", sa.Integer(), server_default="0", nullable=False),
        sa.Column("email_resends", sa.Integer(), server_default="0", nullable=False),
        sa.Column("mobile_resends", sa.Integer(), server_default="0", nullable=False),
        sa.Column("email_last_sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("mobile_last_sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("provisioned_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.CheckConstraint(
            "status IN ('pending', 'verified', 'provisioning', "
            "'provisioned', 'expired', 'failed')",
            name="ck_pending_registrations_status",
        ),
        sa.CheckConstraint(
            "email_attempts >= 0 AND mobile_attempts >= 0",
            name="ck_pending_registrations_attempts",
        ),
        sa.CheckConstraint(
            "email_resends >= 0 AND mobile_resends >= 0",
            name="ck_pending_registrations_resends",
        ),
    )

    op.create_index(
        "ix_pending_registrations_email",
        "pending_registrations",
        ["email"],
    )
    op.create_index(
        "ix_pending_registrations_mobile",
        "pending_registrations",
        ["mobile"],
    )
    op.create_index(
        "ix_pending_registrations_status_expiry",
        "pending_registrations",
        ["status", "expires_at"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_pending_registrations_status_expiry",
        table_name="pending_registrations",
    )
    op.drop_index(
        "ix_pending_registrations_mobile",
        table_name="pending_registrations",
    )
    op.drop_index(
        "ix_pending_registrations_email",
        table_name="pending_registrations",
    )
    op.drop_table("pending_registrations")

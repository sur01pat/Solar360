
"""database foundation

Revision ID: c505db373db5
Revises:
Create Date: 2026-12-18 20:41:07.438941
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "c505db373db5"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Ensure the restricted application role exists.
    op.execute("""
        DO $$
        BEGIN
            IF NOT EXISTS (
                SELECT 1 FROM pg_roles WHERE rolname = 'app_user'
            ) THEN
                CREATE ROLE app_user LOGIN
                    NOSUPERUSER NOCREATEDB NOCREATEROLE
                    NOREPLICATION NOBYPASSRLS;
            END IF;
        END
        $$;
    """)

    # Tenant registry.
    op.create_table(
        "tenants",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("slug", sa.String(length=100), nullable=False),
        sa.Column("status", sa.String(length=50), nullable=False),
        sa.Column("plan", sa.String(length=50), nullable=False),
        sa.Column("logo_s3_key", sa.String(length=500), nullable=True),
        sa.Column(
            "settings",
            sa.JSON().with_variant(
                postgresql.JSONB(astext_type=sa.Text()),
                "postgresql",
            ),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("slug"),
    )

    # Reusable helper for tenant-scoped tables.
    op.execute("""
        CREATE OR REPLACE FUNCTION enable_rls(target_table regclass)
        RETURNS void
        LANGUAGE plpgsql
        AS $$
        BEGIN
            EXECUTE format(
                'ALTER TABLE %s ENABLE ROW LEVEL SECURITY',
                target_table
            );

            EXECUTE format(
                'CREATE POLICY tenant_isolation ON %s
                 USING (
                    tenant_id = current_setting(
                        ''app.current_tenant_id'', true
                    )::uuid
                 )
                 WITH CHECK (
                    tenant_id = current_setting(
                        ''app.current_tenant_id'', true
                    )::uuid
                 )',
                target_table
            );
        END;
        $$;
    """)

    # Application role can access the tenant registry.
    op.execute("GRANT USAGE ON SCHEMA public TO app_user")
    op.execute("GRANT SELECT, INSERT, UPDATE ON tenants TO app_user")


def downgrade() -> None:
    op.execute("DROP FUNCTION IF EXISTS enable_rls(regclass)")
    op.drop_table("tenants")

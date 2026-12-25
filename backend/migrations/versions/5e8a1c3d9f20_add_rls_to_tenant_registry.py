"""add tenant RLS to tenant registry

Revision ID: 5e8a1c3d9f20
Revises: 4d2f8a1c6e90
"""

from alembic import op

revision = "5e8a1c3d9f20"
down_revision = "4d2f8a1c6e90"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE tenants ENABLE ROW LEVEL SECURITY"
    )

    op.execute(
        """
        CREATE POLICY tenant_isolation ON tenants
        FOR ALL
        USING (
            id = current_setting(
                'app.current_tenant_id', true
            )::uuid
        )
        WITH CHECK (
            id = current_setting(
                'app.current_tenant_id', true
            )::uuid
        )
        """
    )

    op.execute("REVOKE INSERT ON TABLE tenants FROM app_user")


def downgrade() -> None:
    op.execute("GRANT INSERT ON TABLE tenants TO app_user")
    op.execute("DROP POLICY IF EXISTS tenant_isolation ON tenants")
    op.execute("ALTER TABLE tenants DISABLE ROW LEVEL SECURITY")

"""add tenant RLS policies to solar design tables

Revision ID: 4d2f8a1c6e90
Revises: b74bb28f9e93
"""

from alembic import op

revision = "4d2f8a1c6e90"
down_revision = "b74bb28f9e93"
branch_labels = None
depends_on = None

TABLES = (
    "design_records",
    "design_attachments",
    "design_bom_items",
)


def upgrade() -> None:
    for table in TABLES:
        op.execute(
            f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY"
        )

        op.execute(
            f"""
            CREATE POLICY tenant_isolation ON {table}
            FOR ALL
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


def downgrade() -> None:
    for table in reversed(TABLES):
        op.execute(
            f"DROP POLICY IF EXISTS tenant_isolation ON {table}"
        )
        op.execute(
            f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY"
        )

"""add equipment assets tenant access

Revision ID: ff8641495dc0
Revises: e81d26a84b48
"""

from typing import Sequence, Union

from alembic import op

revision: str = "ff8641495dc0"
down_revision: Union[str, Sequence[str], None] = "e81d26a84b48"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("ALTER TABLE equipment_assets ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY tenant_isolation ON equipment_assets
        USING (
            tenant_id =
            current_setting('app.current_tenant_id', true)::uuid
        )
        WITH CHECK (
            tenant_id =
            current_setting('app.current_tenant_id', true)::uuid
        )
    """)
    op.execute(
        "GRANT SELECT, INSERT, UPDATE ON equipment_assets TO app_user"
    )


def downgrade() -> None:
    raise RuntimeError(
        "Forward-only migration. Do not remove equipment asset access."
    )

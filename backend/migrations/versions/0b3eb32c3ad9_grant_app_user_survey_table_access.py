"""grant app user survey table access

Revision ID: 0b3eb32c3ad9
Revises: bad6b7370dca
Create Date: 2026-12-21 23:44:30.445893

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0b3eb32c3ad9'
down_revision: Union[str, Sequence[str], None] = 'bad6b7370dca'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Grant application access to survey tables."""
    op.execute("GRANT SELECT, INSERT, UPDATE ON surveys TO app_user")
    op.execute("GRANT SELECT, INSERT, UPDATE ON survey_activities TO app_user")
    op.execute("GRANT SELECT, INSERT, UPDATE ON survey_photos TO app_user")


def downgrade() -> None:
    """Revoke application access to survey tables."""
    op.execute("REVOKE SELECT, INSERT, UPDATE ON survey_photos FROM app_user")
    op.execute("REVOKE SELECT, INSERT, UPDATE ON survey_activities FROM app_user")
    op.execute("REVOKE SELECT, INSERT, UPDATE ON surveys FROM app_user")

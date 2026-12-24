"""complete inventory management

Revision ID: 8dbd181c3975
Revises: 9c0b0d710958
Create Date: 2026-12-24 05:54:50.506998

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '8dbd181c3975'
down_revision: Union[str, Sequence[str], None] = '6b9994e35f33'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass

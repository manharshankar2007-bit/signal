"""Legacy baseline marker for early local installs.

The original implementation used ``metadata.create_all`` and did not have an
Alembic schema revision. This no-op revision remains as a stable parent for the
first explicit schema migration.

Revision ID: 0001
Revises:
Create Date: 2026-12-17
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Tables are created by SQLAlchemy metadata.create_all on startup.
    # This revision documents the initial baseline for PostgreSQL migration later.
    pass


def downgrade() -> None:
    pass

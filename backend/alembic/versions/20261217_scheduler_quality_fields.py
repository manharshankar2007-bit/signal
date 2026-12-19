"""Add per-source scheduling and summary quality metadata.

Revision ID: a54c9d2e8b17
Revises: 3f4e4a2c7530
Create Date: 2026-12-17
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a54c9d2e8b17"
down_revision: Union[str, None] = "3f4e4a2c7530"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "sources",
        sa.Column("collection_interval_minutes", sa.Integer(), server_default="60", nullable=False),
    )
    op.add_column(
        "summaries",
        sa.Column("quality_status", sa.String(length=24), server_default="pending", nullable=False),
    )
    op.add_column("summaries", sa.Column("quality_flags", sa.JSON(), nullable=True))

    op.execute(
        "UPDATE sources SET collection_interval_minutes = 30 "
        "WHERE category IN ('finance', 'markets')"
    )
    op.execute(
        "UPDATE sources SET collection_interval_minutes = 180 "
        "WHERE category IN ('research', 'science') OR slug LIKE '%arxiv%'"
    )
    op.execute(
        "UPDATE sources SET collection_interval_minutes = 120 "
        "WHERE category IN ('global_affairs', 'geopolitics')"
    )


def downgrade() -> None:
    op.drop_column("summaries", "quality_flags")
    op.drop_column("summaries", "quality_status")
    op.drop_column("sources", "collection_interval_minutes")

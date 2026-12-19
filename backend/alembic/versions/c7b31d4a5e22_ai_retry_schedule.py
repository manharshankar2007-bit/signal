"""Add bounded retry timing for failed local analyses.

Revision ID: c7b31d4a5e22
Revises: a54c9d2e8b17
Create Date: 2026-12-17
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c7b31d4a5e22"
down_revision: Union[str, None] = "a54c9d2e8b17"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "articles",
        sa.Column("ai_attempts", sa.Integer(), server_default="0", nullable=False),
    )
    op.add_column("articles", sa.Column("ai_retry_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("articles", "ai_retry_at")
    op.drop_column("articles", "ai_attempts")

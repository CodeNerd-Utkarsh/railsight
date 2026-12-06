"""review old severity (#10)

Revision ID: c4e7a9b1d2f3
Revises: 8b1d2e4f5a60
Create Date: 2026-12-06 23:55:00
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "c4e7a9b1d2f3"
down_revision: str | None = "8b1d2e4f5a60"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("review", sa.Column("old_severity", sa.Integer(), nullable=True))


def downgrade() -> None:
    op.drop_column("review", "old_severity")

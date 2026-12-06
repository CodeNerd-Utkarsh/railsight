"""inspection results (#6)

Revision ID: 8b1d2e4f5a60
Revises: 066aa36933f7
Create Date: 2026-12-06 23:30:00
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "8b1d2e4f5a60"
down_revision: str | None = "066aa36933f7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "vehicle_pass", sa.Column("inspected_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column("vehicle_pass", sa.Column("model_version", sa.String(length=60), nullable=True))
    op.add_column("captured_image", sa.Column("quality_ok", sa.Boolean(), nullable=True))


def downgrade() -> None:
    op.drop_column("captured_image", "quality_ok")
    op.drop_column("vehicle_pass", "model_version")
    op.drop_column("vehicle_pass", "inspected_at")

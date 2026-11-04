"""voice line language

Revision ID: 0019
Revises: 0018
Create Date: 2026-11-02 20:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0019"
down_revision: str | None = "0018"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "voice_lines",
        sa.Column("language", sa.String(length=10), server_default="en", nullable=False),
    )


def downgrade() -> None:
    op.drop_column("voice_lines", "language")

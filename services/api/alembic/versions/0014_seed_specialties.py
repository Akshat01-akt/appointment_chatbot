"""seed specialties, starter services and qualifications

Revision ID: 0014
Revises: 0013
Create Date: 2026-10-31 13:00:00
"""

from collections.abc import Sequence

from alembic import op

from app.seed.specialties_v1 import delete_seed, insert_seed

revision: str = "0014"
down_revision: str | None = "0013"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    insert_seed(op.get_bind())


def downgrade() -> None:
    delete_seed(op.get_bind())

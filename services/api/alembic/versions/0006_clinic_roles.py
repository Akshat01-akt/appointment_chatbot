"""clinic roles

Revision ID: 0006
Revises: 0005
Create Date: 2026-10-26 10:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Roles are stored by enum member name (non-native enum strings).
_UP = {"ADMIN": "CLINIC_ADMIN", "RECEPTIONIST_MANAGER": "BRANCH_ADMIN", "STAFF": "RECEPTIONIST"}
_DOWN = {
    "CLINIC_ADMIN": "ADMIN",
    "BRANCH_ADMIN": "RECEPTIONIST_MANAGER",
    "DOCTOR": "STAFF",
    "RECEPTIONIST": "STAFF",
}


def _remap(mapping: dict[str, str]) -> None:
    for old, new in mapping.items():
        for stmt in (
            sa.text("UPDATE memberships SET role = :new WHERE role = :old"),
            sa.text("UPDATE invitations SET role = :new WHERE role = :old"),
        ):
            op.get_bind().execute(stmt, {"new": new, "old": old})


def upgrade() -> None:
    _remap(_UP)


def downgrade() -> None:
    _remap(_DOWN)

"""branch-aware scheduling: branch on weekly hours and on appointments

Revision ID: 0009
Revises: 0008
Create Date: 2026-10-26 14:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0009"
down_revision: str | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

FIRST_BRANCH = """
    (SELECT l.id FROM locations l
     WHERE l.organization_id = {table}.organization_id
     ORDER BY l.created_at, l.id LIMIT 1)
"""


def upgrade() -> None:
    op.add_column("staff_availability", sa.Column("location_id", sa.UUID(), nullable=True))
    op.add_column("appointments", sa.Column("location_id", sa.UUID(), nullable=True))

    # Backfill existing data.
    # 1. An organization whose branches were all deleted gets "Main" back (as in 0007).
    op.execute(
        """
        INSERT INTO locations (id, organization_id, name, timezone, is_active, created_at, updated_at)
        SELECT gen_random_uuid(), o.id, 'Main', o.timezone, true, now(), now()
        FROM organizations o
        WHERE NOT EXISTS (SELECT 1 FROM locations l WHERE l.organization_id = o.id)
        """
    )
    # 2. Weekly hours and appointments move to the organization's first branch.
    for table in ("staff_availability", "appointments"):
        op.execute(f"UPDATE {table} SET location_id = {FIRST_BRANCH.format(table=table)}")  # noqa: S608
    # 3. A doctor works at every branch they have hours or appointments at.
    op.execute(
        """
        INSERT INTO staff_locations (staff_id, location_id, organization_id)
        SELECT staff_id, location_id, organization_id FROM staff_availability
        UNION
        SELECT staff_id, location_id, organization_id FROM appointments
        ON CONFLICT DO NOTHING
        """
    )

    op.alter_column("staff_availability", "location_id", nullable=False)
    op.alter_column("appointments", "location_id", nullable=False)
    op.create_foreign_key(
        op.f("fk_staff_availability_location_id_locations"),
        "staff_availability",
        "locations",
        ["location_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        op.f("fk_appointments_location_id_locations"),
        "appointments",
        "locations",
        ["location_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_index(op.f("ix_appointments_location_id"), "appointments", ["location_id"])


def downgrade() -> None:
    # Staff branch assignments added by the backfill are kept: they are ordinary rows by now.
    op.drop_index(op.f("ix_appointments_location_id"), table_name="appointments")
    op.drop_constraint(
        op.f("fk_appointments_location_id_locations"), "appointments", type_="foreignkey"
    )
    op.drop_constraint(
        op.f("fk_staff_availability_location_id_locations"),
        "staff_availability",
        type_="foreignkey",
    )
    op.drop_column("appointments", "location_id")
    op.drop_column("staff_availability", "location_id")

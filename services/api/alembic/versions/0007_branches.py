"""branches: location contact fields, staff and membership branch assignment

Revision ID: 0007
Revises: 0006
Create Date: 2026-10-26 12:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("locations", sa.Column("phone", sa.String(length=50), nullable=True))
    op.add_column("locations", sa.Column("email", sa.String(length=320), nullable=True))
    op.add_column(
        "locations",
        sa.Column("is_active", sa.Boolean(), server_default="true", nullable=False),
    )
    op.create_table(
        "staff_locations",
        sa.Column("staff_id", sa.UUID(), nullable=False),
        sa.Column("location_id", sa.UUID(), nullable=False),
        sa.Column("organization_id", sa.UUID(), nullable=False),
        sa.ForeignKeyConstraint(["location_id"], ["locations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["staff_id"], ["staff.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("staff_id", "location_id"),
    )
    op.create_index(
        op.f("ix_staff_locations_organization_id"), "staff_locations", ["organization_id"]
    )
    op.create_table(
        "membership_locations",
        sa.Column("membership_id", sa.UUID(), nullable=False),
        sa.Column("location_id", sa.UUID(), nullable=False),
        sa.Column("organization_id", sa.UUID(), nullable=False),
        sa.ForeignKeyConstraint(["location_id"], ["locations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["membership_id"], ["memberships.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("membership_id", "location_id"),
    )
    op.create_index(
        op.f("ix_membership_locations_organization_id"),
        "membership_locations",
        ["organization_id"],
    )

    # Backfill existing data.
    # 1. Every organization without a branch gets "Main" in the organization's timezone.
    op.execute(
        """
        INSERT INTO locations (id, organization_id, name, timezone, is_active, created_at, updated_at)
        SELECT gen_random_uuid(), o.id, 'Main', o.timezone, true, now(), now()
        FROM organizations o
        WHERE NOT EXISTS (SELECT 1 FROM locations l WHERE l.organization_id = o.id)
        """
    )
    # 2. Every staff member works at every branch of their organization.
    op.execute(
        """
        INSERT INTO staff_locations (staff_id, location_id, organization_id)
        SELECT s.id, l.id, s.organization_id
        FROM staff s JOIN locations l ON l.organization_id = s.organization_id
        """
    )
    # 3. Every branch admin may access every branch of their organization.
    op.execute(
        """
        INSERT INTO membership_locations (membership_id, location_id, organization_id)
        SELECT m.id, l.id, m.organization_id
        FROM memberships m JOIN locations l ON l.organization_id = m.organization_id
        WHERE m.role = 'BRANCH_ADMIN'
        """
    )


def downgrade() -> None:
    # The backfilled "Main" branches are kept: they are ordinary locations by now.
    op.drop_index(
        op.f("ix_membership_locations_organization_id"), table_name="membership_locations"
    )
    op.drop_table("membership_locations")
    op.drop_index(op.f("ix_staff_locations_organization_id"), table_name="staff_locations")
    op.drop_table("staff_locations")
    op.drop_column("locations", "is_active")
    op.drop_column("locations", "email")
    op.drop_column("locations", "phone")

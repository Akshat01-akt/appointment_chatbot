"""doctor login link on memberships and doctor grants

Revision ID: 0008
Revises: 0007
Create Date: 2026-10-26 13:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("memberships", sa.Column("staff_id", sa.UUID(), nullable=True))
    op.create_foreign_key(
        "fk_memberships_staff_id_staff",
        "memberships",
        "staff",
        ["staff_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index(
        "uq_memberships_staff_id",
        "memberships",
        ["staff_id"],
        unique=True,
        postgresql_where=sa.text("staff_id IS NOT NULL"),
    )
    op.create_table(
        "doctor_grants",
        sa.Column("membership_id", sa.UUID(), nullable=False),
        sa.Column("staff_id", sa.UUID(), nullable=False),
        sa.Column("organization_id", sa.UUID(), nullable=False),
        sa.ForeignKeyConstraint(["membership_id"], ["memberships.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["staff_id"], ["staff.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("membership_id", "staff_id"),
    )
    op.create_index(op.f("ix_doctor_grants_organization_id"), "doctor_grants", ["organization_id"])


def downgrade() -> None:
    op.drop_index(op.f("ix_doctor_grants_organization_id"), table_name="doctor_grants")
    op.drop_table("doctor_grants")
    op.drop_index("uq_memberships_staff_id", table_name="memberships")
    op.drop_constraint("fk_memberships_staff_id_staff", "memberships", type_="foreignkey")
    op.drop_column("memberships", "staff_id")

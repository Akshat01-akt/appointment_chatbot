"""staff specialty and qualifications

Revision ID: 0015
Revises: 0014
Create Date: 2026-10-31 14:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0015"
down_revision: str | None = "0014"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("staff", sa.Column("specialty_id", sa.UUID(), nullable=True))
    op.create_index(op.f("ix_staff_specialty_id"), "staff", ["specialty_id"], unique=False)
    op.create_foreign_key(
        "fk_staff_specialty_id_specialties",
        "staff",
        "specialties",
        ["specialty_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_table(
        "staff_qualifications",
        sa.Column("staff_id", sa.UUID(), nullable=False),
        sa.Column("qualification_id", sa.UUID(), nullable=False),
        sa.Column("organization_id", sa.UUID(), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["qualification_id"],
            ["qualifications.id"],
            name="fk_staff_qualifications_qualification_id_qualifications",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(["staff_id"], ["staff.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("staff_id", "qualification_id"),
    )
    op.create_index(
        op.f("ix_staff_qualifications_organization_id"),
        "staff_qualifications",
        ["organization_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_staff_qualifications_qualification_id"),
        "staff_qualifications",
        ["qualification_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_table("staff_qualifications")
    op.drop_constraint("fk_staff_specialty_id_specialties", "staff", type_="foreignkey")
    op.drop_index(op.f("ix_staff_specialty_id"), table_name="staff")
    op.drop_column("staff", "specialty_id")

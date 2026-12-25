"""Find other clinics on the platform that offer what a patient asked for.

Only a clinic's public listing leaves this module: name, address, phone, booking link and the
names of the matching services or doctor titles. Never a doctor's name, a price, a patient or an
email. A clinic is listed only while it is active and its receptionist is published (that is when
its public booking page exists).
"""

import re
import uuid
from dataclasses import dataclass

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.conversation import ReceptionistConfig, ReceptionistStatus
from app.models.location import Location
from app.models.masters import Specialty
from app.models.organization import Organization, OrganizationStatus
from app.models.scheduling import Service, Staff

MAX_CLINICS = 3
MAX_OFFERS = 3
# Words that say nothing about what is wanted; a search made only of them finds nothing, so it
# cannot be used to list every clinic.
_FILLER = {
    "service", "services", "treatment", "treatments", "doctor", "doctors", "clinic", "clinics",
    "specialist", "appointment", "need", "want", "with", "have", "that", "this", "your", "from",
}  # fmt: skip


@dataclass(frozen=True)
class OtherClinic:
    name: str
    slug: str
    address: str | None
    phone: str | None
    offers: list[str]


def stems(term: str) -> list[str]:
    """Lower-case word starts, so "cardiology" also finds a "Cardiologist"."""
    words = re.findall(r"[a-z]+", term.lower())
    return list(
        dict.fromkeys(
            w[:-3] if len(w) >= 8 else w for w in words if len(w) >= 4 and w not in _FILLER
        )
    )


async def find_other_clinics(
    db: AsyncSession, current_org_id: uuid.UUID, term: str
) -> list[OtherClinic]:
    wanted = stems(term)
    if not wanted:
        return []
    listed = (
        select(Organization.id)
        .join(ReceptionistConfig, ReceptionistConfig.organization_id == Organization.id)
        .where(
            Organization.status == OrganizationStatus.ACTIVE,
            ReceptionistConfig.status == ReceptionistStatus.PUBLISHED,
            Organization.id != current_org_id,
        )
    )
    patterns = [f"%{w}%" for w in wanted]
    services = select(Service.organization_id, Service.name).where(
        Service.is_active,
        Service.organization_id.in_(listed),
        or_(*(Service.name.ilike(p) for p in patterns)),
    )
    titles = select(Staff.organization_id, Staff.title).where(
        Staff.is_active,
        Staff.title.is_not(None),
        Staff.organization_id.in_(listed),
        or_(*(Staff.title.ilike(p) for p in patterns)),
    )
    specialties = (
        select(Staff.organization_id, Specialty.name)
        .join(Specialty, Specialty.id == Staff.specialty_id)
        .where(
            Staff.is_active,
            Staff.organization_id.in_(listed),
            or_(*(Specialty.name.ilike(p) for p in patterns)),
        )
    )
    labels: dict[uuid.UUID, list[str]] = {}
    for query in (services, titles, specialties):
        for org_id, label in (await db.execute(query)).all():
            found = labels.setdefault(org_id, [])
            if label and label not in found:
                found.append(label)

    def score(org_id: uuid.UUID) -> int:
        text = " ".join(labels[org_id]).lower()
        return sum(1 for w in wanted if w in text)

    if not labels:
        return []
    best = max(score(o) for o in labels)
    organizations = (
        (
            await db.execute(
                select(Organization)
                .where(Organization.id.in_([o for o in labels if score(o) == best]))
                .order_by(Organization.name)
                .limit(MAX_CLINICS)
            )
        )
        .scalars()
        .all()
    )
    branches: dict[uuid.UUID, Location] = {}
    rows = await db.execute(
        select(Location)
        .where(Location.organization_id.in_([o.id for o in organizations]), Location.is_active)
        .order_by(Location.created_at)
    )
    for branch in rows.scalars():
        branches.setdefault(branch.organization_id, branch)
    return [
        OtherClinic(
            name=o.name,
            slug=o.slug,
            address=branches[o.id].address if o.id in branches else None,
            phone=branches[o.id].phone if o.id in branches else None,
            offers=labels[o.id][:MAX_OFFERS],
        )
        for o in organizations
    ]

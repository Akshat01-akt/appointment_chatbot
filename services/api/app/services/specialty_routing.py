"""Route a patient's own words to a specialty, and spot emergencies. No model call, no diagnosis.

Normalisation (used for every comparison here): lowercase, apostrophes dropped ("can't" ->
"cant"), every other non-letter/digit becomes a space, then split into words. Matching is on whole
words only, so "scaling" never matches inside "escalating" and "fever" never inside "feverish".

Matching method (`rank_specialties`), on the shared specialties plus this clinic's own private ones
(other clinics' rows and inactive rows never take part):

1. Vocabulary. Each specialty's phrases are its name, keywords and symptoms. A private phrase that
   equals or contains (as whole words) any shared phrase is ignored, so a clinic's private entries
   can never take a shared keyword away from a shared specialty ("no shadowing").
2. Children. If the text names a child (child, kid, baby, infant, toddler, newborn ...) and the
   shared Pediatrician is active, the shared General Physician leaves the pool (children's
   everyday illness goes to the pediatrician). "son" or "daughter" alone may mean an adult, so
   then the General Physician stays and step 5 makes the answer ambiguous between the two. Without
   any child word the Pediatrician leaves the pool, because its symptoms (rash, cough, ear pain)
   are adult words too.
3. Phrase pass. Every phrase is found as a contiguous run of whole words. A match whose span lies
   strictly inside a longer match (of any specialty) is dropped: the longest, most specific phrase
   wins ("child fever" beats "fever", "skin rash" beats "rash"). A specialty scores the total word
   length of its distinct surviving spans.
4. Word pass, only when no phrase matched. Each word of the text that belongs to exactly one
   specialty's vocabulary (ignoring common words such as "my", "pain", "doctor") scores one point
   for that specialty ("tooth infection" -> "tooth" -> Dentist). Private specialties score only on
   words that no shared specialty uses.
5. Result. The highest score wins; equal top scores are `ambiguous` (e.g. "back pain" is both
   Orthopedist and Physiotherapist). With a child word, the Pediatrician is added to a top set that
   lacks it, which makes it `ambiguous` (e.g. "tooth infection in my child"). No score is `none`.

Emergency detection (`is_emergency`) is a separate, conservative list of whole phrases (chest pain,
can't breathe, unconscious, suicidal, overdose, seizure ...) and takes precedence over routing.
Negation is ignored on purpose: "no chest pain" counts as an emergency, because a false alarm only
adds one sentence while a missed emergency could cost a life.

Routing is used only once the clinic has set a specialty on at least one active doctor
(`clinic_uses_specialties`); until then Maya books from the directory as before.

Doctors (`doctors_for_specialty`): active, with at least one active service, and whose specialty is
the given one; doctors with no specialty count as General Physician. Everything is by id.
"""

import re
import uuid
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from typing import Literal

from sqlalchemy import and_, exists, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.masters import Specialty
from app.models.scheduling import Service, Staff, StaffService
from app.repositories.masters import MasterRepository

GENERAL_PHYSICIAN = "general physician"
PEDIATRICIAN = "pediatrician"

CHILD_WORDS = frozenset(
    "child children childs kid kids baby babies babys infant infants toddler toddlers "
    "newborn newborns".split()
)
# Words for a child that may also be an adult.
OFFSPRING_WORDS = frozenset("son sons daughter daughters".split())

# Words that say nothing about which specialty is meant.
COMMON_WORDS = frozenset(
    "a an and the of in on at to for with from by or after before while since during my me "
    "i im ive id is am are was were be been has have had having it its this that these those "
    "not no very some any need want like please help get see go would could can will "
    "doctor doctors dr specialist specialists physician clinic hospital appointment visit "
    "check checkup test problem problems issue issues pain painful high low new old".split()
)

# Conservative: an ordinary request mentioning one of these still gets the emergency answer.
EMERGENCY_PHRASES = [
    "chest pain",
    "chest tightness",
    "crushing chest",
    "heart attack",
    "cant breathe",
    "cant breath",
    "cannot breathe",
    "cannot breath",
    "can not breathe",
    "can not breath",
    "unable to breathe",
    "unable to breath",
    "not able to breathe",
    "not able to breath",
    "hard to breathe",
    "hard to breath",
    "difficult to breathe",
    "difficult to breath",
    "difficulty breathing",
    "difficulty in breathing",
    "trouble breathing",
    "struggling to breathe",
    "not breathing",
    "stopped breathing",
    "gasping for breath",
    "choking",
    "severe bleeding",
    "bleeding heavily",
    "bleeding wont stop",
    "uncontrolled bleeding",
    "bleeding in pregnancy",
    "bleeding during pregnancy",
    "coughing blood",
    "coughing up blood",
    "vomiting blood",
    "unconscious",
    "unresponsive",
    "passed out",
    "fainted",
    "collapsed",
    "not waking up",
    "having a stroke",
    "stroke symptoms",
    "signs of stroke",
    "face drooping",
    "slurred speech",
    "sudden numbness",
    "sudden weakness",
    "sudden vision loss",
    "sudden loss of vision",
    "chemical splash",
    "suicidal",
    "suicide",
    "kill myself",
    "end my life",
    "want to die",
    "self harm",
    "hurt myself",
    "overdose",
    "overdosed",
    "too many pills",
    "poisoned",
    "swallowed poison",
    "seizure",
    "seizures",
    "convulsion",
    "convulsions",
    "having a fit",
    "severe allergic reaction",
    "anaphylaxis",
    "anaphylactic",
    "throat closing",
    "throat is closing",
    "tongue swelling",
    "severe burn",
    "severe burns",
    "severe head injury",
    "serious accident",
]

HONORIFICS = frozenset({"dr", "doctor", "prof", "mr", "mrs", "ms", "miss"})

Words = tuple[str, ...]


def normalise(text: str) -> Words:
    text = re.sub(r"['’`]", "", text.lower())
    return tuple(re.sub(r"[^a-z0-9]+", " ", text).split())


def _spans(words: Words, phrase: Words) -> list[tuple[int, int]]:
    n = len(phrase)
    if not n:
        return []
    return [(i, i + n) for i in range(len(words) - n + 1) if words[i : i + n] == phrase]


def _contains(outer: Words, inner: Words) -> bool:
    return bool(_spans(outer, inner))


_EMERGENCY = [normalise(p) for p in EMERGENCY_PHRASES]


def is_emergency(text: str) -> bool:
    words = normalise(text)
    return any(_contains(words, phrase) for phrase in _EMERGENCY)


def patient_named_doctor(messages: Iterable[str], doctor_name: str) -> bool:
    """Whether the patient's own words name this doctor: the full name without a title, or
    "dr"/"doctor" followed by one of the doctor's names. A bare surname is not enough, and
    initials (name parts under three letters) never count on their own."""
    name = tuple(w for w in normalise(doctor_name) if w not in HONORIFICS)
    parts = [part for part in name if len(part) >= 3]
    if not parts:
        return False
    wanted = [name] + [(title, part) for part in parts for title in ("dr", "doctor")]
    for message in messages:
        words = normalise(message)
        if any(_contains(words, phrase) for phrase in wanted):
            return True
    return False


@dataclass
class SpecialtyMatch:
    status: Literal["match", "ambiguous", "none"]
    candidates: list[Specialty] = field(default_factory=list)


def _is_shared(row: Specialty, name: str) -> bool:
    return row.organization_id is None and row.name.strip().lower() == name


def rank_specialties(
    text: str, specialties: Sequence[Specialty], org_id: uuid.UUID
) -> SpecialtyMatch:
    """The pure matcher; see the module docstring for the method."""
    pool = [
        s
        for s in specialties
        if s.is_active and (s.organization_id is None or s.organization_id == org_id)
    ]
    words = normalise(text)

    def phrases_of(row: Specialty) -> set[Words]:
        found = {normalise(p) for p in [row.name, *row.keywords, *row.symptoms]}
        return {p for p in found if p}

    shared_phrases = set().union(*(phrases_of(s) for s in pool if s.organization_id is None))
    shared_words = {w for p in shared_phrases for w in p}
    vocab: dict[uuid.UUID, set[Words]] = {}
    for row in pool:
        phrases = phrases_of(row)
        if row.organization_id is not None:  # private: never shadow a shared phrase
            phrases = {
                p for p in phrases if not any(_contains(p, shared) for shared in shared_phrases)
            }
        vocab[row.id] = phrases

    pediatrician = next((s for s in pool if _is_shared(s, PEDIATRICIAN)), None)
    certain_child = any(w in CHILD_WORDS for w in words)
    child = pediatrician is not None and (certain_child or any(w in OFFSPRING_WORDS for w in words))
    if pediatrician is not None and not child:
        pool = [s for s in pool if not _is_shared(s, PEDIATRICIAN)]
    if child and certain_child:
        pool = [s for s in pool if not _is_shared(s, GENERAL_PHYSICIAN)]

    # Phrase pass: whole phrases, longest span wins.
    matches = [
        (row.id, span) for row in pool for phrase in vocab[row.id] for span in _spans(words, phrase)
    ]
    kept = [
        (sid, (a, b))
        for sid, (a, b) in matches
        if not any(c <= a and b <= d and (d - c) > (b - a) for _, (c, d) in matches)
    ]
    scores: dict[uuid.UUID, int] = {}
    for sid, (a, b) in set(kept):
        scores[sid] = scores.get(sid, 0) + (b - a)

    # Word pass: words that point to exactly one specialty.
    if not scores:
        owners: dict[str, set[uuid.UUID]] = {}
        for row in pool:
            for word in {w for p in vocab[row.id] for w in p}:
                if row.organization_id is not None and word in shared_words:
                    continue
                owners.setdefault(word, set()).add(row.id)
        for word in set(words) - COMMON_WORDS:
            if len(owners.get(word, ())) == 1:
                (sid,) = owners[word]
                scores[sid] = scores.get(sid, 0) + 1

    by_id = {s.id: s for s in pool}
    top = max(scores.values(), default=0)
    best = sorted((by_id[sid] for sid, v in scores.items() if v == top), key=lambda s: s.name)
    if child and pediatrician is not None and pediatrician not in best:
        best = sorted([*best, pediatrician], key=lambda s: s.name)
    if not best:
        return SpecialtyMatch("none")
    return SpecialtyMatch("match" if len(best) == 1 else "ambiguous", best)


async def match_specialty(db: AsyncSession, org_id: uuid.UUID, text: str) -> SpecialtyMatch:
    return rank_specialties(text, await MasterRepository(db).specialties_for(org_id), org_id)


async def clinic_uses_specialties(db: AsyncSession, org_id: uuid.UUID) -> bool:
    """Whether any active doctor of the clinic has a specialty set."""
    result = await db.execute(
        select(Staff.id)
        .where(
            Staff.organization_id == org_id,
            Staff.is_active.is_(True),
            Staff.specialty_id.is_not(None),
        )
        .limit(1)
    )
    return result.first() is not None


async def general_physician_id(db: AsyncSession) -> uuid.UUID | None:
    """The shared General Physician; doctors without a specialty count as one."""
    result = await db.execute(
        select(Specialty.id).where(
            Specialty.organization_id.is_(None), Specialty.name.ilike(GENERAL_PHYSICIAN)
        )
    )
    return result.scalars().first()


def effective_specialty_id(staff: Staff, general_id: uuid.UUID | None) -> uuid.UUID | None:
    return staff.specialty_id if staff.specialty_id is not None else general_id


async def doctors_for_specialty(
    db: AsyncSession, org_id: uuid.UUID, specialty_id: uuid.UUID
) -> list[Staff]:
    """This clinic's active doctors in the specialty who offer at least one active service.
    Doctors with no specialty are included only for the shared General Physician."""
    in_specialty = Staff.specialty_id == specialty_id
    if specialty_id == await general_physician_id(db):
        in_specialty = or_(in_specialty, Staff.specialty_id.is_(None))
    offers_active = exists().where(
        and_(
            StaffService.staff_id == Staff.id,
            StaffService.organization_id == org_id,
            Service.id == StaffService.service_id,
            Service.organization_id == org_id,
            Service.is_active.is_(True),
        )
    )
    result = await db.execute(
        select(Staff)
        .where(Staff.organization_id == org_id, Staff.is_active.is_(True), in_specialty)
        .where(offers_active)
        .order_by(Staff.name, Staff.id)
    )
    return list(result.scalars())


async def first_active_services(
    db: AsyncSession, org_id: uuid.UUID, staff_ids: list[uuid.UUID]
) -> dict[uuid.UUID, Service]:
    """Each doctor's first active service by name: the one their next free slot is shown for."""
    result = await db.execute(
        select(StaffService.staff_id, Service)
        .join(Service, Service.id == StaffService.service_id)
        .where(
            StaffService.organization_id == org_id,
            StaffService.staff_id.in_(staff_ids),
            Service.organization_id == org_id,
            Service.is_active.is_(True),
        )
        .order_by(Service.name, Service.id)
    )
    first: dict[uuid.UUID, Service] = {}
    for staff_id, service in result.all():
        first.setdefault(staff_id, service)
    return first

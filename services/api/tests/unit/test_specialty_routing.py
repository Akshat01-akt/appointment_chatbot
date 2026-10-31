"""Need-to-specialty routing and emergency detection, against the shared seed held in memory."""

import uuid

import pytest

from app.models.masters import Specialty
from app.seed.specialties_v1 import SPECIALTIES
from app.services.specialty_routing import (
    is_emergency,
    patient_named_doctor,
    rank_specialties,
)

CLINIC = uuid.uuid4()
OTHER_CLINIC = uuid.uuid4()


def _row(spec: dict[str, object], org: uuid.UUID | None = None, **extra: object) -> Specialty:
    return Specialty(
        id=uuid.uuid4(),
        organization_id=org,
        name=spec["name"],
        slug=spec.get("slug", "custom"),
        keywords=list(spec.get("keywords", [])),  # type: ignore[call-overload]
        symptoms=list(spec.get("symptoms", [])),  # type: ignore[call-overload]
        wording_notes=None,
        intake_questions=[],
        is_active=extra.get("is_active", True),
    )


SHARED = [_row(spec) for spec in SPECIALTIES]


def _names(text: str, rows: list[Specialty] = SHARED) -> tuple[str, list[str]]:
    found = rank_specialties(text, rows, CLINIC)
    return found.status, sorted(c.name for c in found.candidates)


CLEAR_PHRASES = {
    "General Physician": [
        "I have had viral fever since Monday",
        "cold and cough for three days",
        "need a general checkup",
        "my sugar check is due",
        "I think it is typhoid",
    ],
    "Dentist": [
        "root canal",
        "I have a toothache",
        "bleeding gums since a week",
        "wisdom tooth removal",
        "I need a dentist",
    ],
    "Dermatologist": [
        "skin rash",
        "lots of pimples on my face",
        "hair fall and dandruff",
        "I have a rash on my arm",
        "SKIN-RASH!!",
    ],
    "Pediatrician": [
        "my child has fever",
        "newborn check please",
        "baby vaccination",
        "my toddler is not eating",
    ],
    "Gynecologist": [
        "irregular periods",
        "I have pcos",
        "missed period this month",
        "pregnancy check",
    ],
    "Orthopedist": [
        "knee pain when climbing stairs",
        "I think I have a fracture in my arm",
        "slip disc",
        "sciatica down my leg",
    ],
    "ENT Specialist": [
        "ear pain",
        "blocked nose for a week",
        "tonsillitis again",
        "my husband's snoring",
    ],
    "Eye Doctor": [
        "blurred vision",
        "I need new glasses",
        "red eye since yesterday",
        "cataract",
    ],
    "Cardiologist": [
        "palpitations at night",
        "I need an ECG",
        "high cholesterol",
        "2D echo",
    ],
    "Physiotherapist": [
        "physiotherapy after my knee surgery",
        "frozen shoulder",
        "muscle strain from the gym",
        "posture correction",
    ],
}


@pytest.mark.parametrize(
    ("expected", "phrase"),
    [(name, phrase) for name, phrases in CLEAR_PHRASES.items() for phrase in phrases],
)
def test_clear_phrases_match_one_specialty(expected: str, phrase: str) -> None:
    assert _names(phrase) == ("match", [expected])


def test_every_specialty_has_at_least_three_sample_phrases() -> None:
    assert {s["name"] for s in SPECIALTIES} == set(CLEAR_PHRASES)
    assert all(len(p) >= 3 for p in CLEAR_PHRASES.values())


def test_a_child_with_a_tooth_problem_is_ambiguous_between_dentist_and_pediatrician() -> None:
    assert _names("tooth infection in my child") == ("ambiguous", ["Dentist", "Pediatrician"])
    assert _names("my son has an ear infection") == (
        "ambiguous",
        ["ENT Specialist", "Pediatrician"],
    )


def test_a_son_or_daughter_may_be_an_adult_so_ask_between_gp_and_pediatrician() -> None:
    assert _names("my son has fever") == ("ambiguous", ["General Physician", "Pediatrician"])
    assert _names("my daughter has a fever") == (
        "ambiguous",
        ["General Physician", "Pediatrician"],
    )
    # A word that only fits a child still goes straight to the pediatrician.
    assert _names("my son is a toddler with fever") == ("match", ["Pediatrician"])


def test_ties_between_specialties_are_ambiguous() -> None:
    assert _names("back pain") == ("ambiguous", ["Orthopedist", "Physiotherapist"])
    assert _names("neck pain since a fall") == ("ambiguous", ["Orthopedist", "Physiotherapist"])


def test_the_longest_phrase_wins_over_a_phrase_inside_it() -> None:
    # "fever" (general physician) sits inside "child fever" (pediatrician).
    assert _names("child fever") == ("match", ["Pediatrician"])
    assert _names("fever") == ("match", ["General Physician"])
    # "rash" (pediatrician) sits inside "skin rash" (dermatologist).
    assert _names("skin rash on my baby") == ("ambiguous", ["Dermatologist", "Pediatrician"])


def test_words_match_only_as_whole_words() -> None:
    assert _names("the bill keeps escalating") == ("none", [])  # not "scaling"
    assert _names("feverish") == ("none", [])  # not "fever"
    assert _names("earpain") == ("none", [])


def test_gibberish_and_empty_text_match_nothing() -> None:
    assert _names("asdf qwerty zxcv") == ("none", [])
    assert _names("") == ("none", [])
    assert _names("   ?!  ") == ("none", [])
    assert _names("I want a doctor") == ("none", [])


def test_inactive_specialties_do_not_route() -> None:
    rows = [r for r in SHARED if r.name != "Dermatologist"]
    rows.append(_row({"name": "Dermatologist", "keywords": ["skin rash"]}, is_active=False))
    assert _names("skin rash", rows) == ("none", [])


def test_the_clinics_private_specialty_routes_but_another_clinics_never_does() -> None:
    mine = _row({"name": "Sleep Clinic", "keywords": ["insomnia", "sleep apnea"]}, CLINIC)
    theirs = _row({"name": "Hair Studio", "keywords": ["hair transplant"]}, OTHER_CLINIC)
    rows = [*SHARED, mine, theirs]
    found = rank_specialties("I have insomnia", rows, CLINIC)
    assert found.status == "match" and found.candidates == [mine]
    # Only the shared word "hair" counts; the other clinic's "hair transplant" is invisible.
    assert _names("hair transplant", rows) == ("match", ["Dermatologist"])


def test_private_keywords_cannot_shadow_shared_ones() -> None:
    mine = _row(
        {
            "name": "Sleep Clinic",
            "keywords": ["snoring", "severe knee pain", "Ear Pain", "insomnia"],
            "symptoms": ["skin rash"],
        },
        CLINIC,
    )
    rows = [*SHARED, mine]
    assert _names("snoring", rows) == ("match", ["ENT Specialist"])
    assert _names("ear pain!", rows) == ("match", ["ENT Specialist"])
    assert _names("severe knee pain", rows) == ("match", ["Orthopedist"])
    assert _names("skin rash", rows) == ("match", ["Dermatologist"])
    assert _names("insomnia", rows) == ("match", ["Sleep Clinic"])


@pytest.mark.parametrize(
    "text",
    [
        "chest pain",
        "I have CHEST PAIN since an hour",
        "can't breathe",
        "I can’t breathe properly",
        "cannot breathe",
        "difficulty breathing",
        "severe bleeding from a cut",
        "my father is unconscious",
        "I think she is having a stroke",
        "stroke symptoms, face drooping",
        "I feel suicidal",
        "I want to kill myself",
        "he took an overdose",
        "my son had a seizure",
        "severe allergic reaction to peanuts",
        "chest pain, I want a skin doctor",
        "I want a skin doctor. Also chest pain.",
        "I am not able to breathe",
        "cant breath",
        "I can't breath",
        "it's hard to breathe",
        "difficult to breathe since morning",
        "she fainted in the kitchen",
        "he passed out",
    ],
)
def test_emergency_phrases_are_detected(text: str) -> None:
    assert is_emergency(text)


@pytest.mark.parametrize(
    "text",
    [
        "skin rash",
        "I bought a chest of drawers",
        "back pain",
        "physiotherapy after a stroke, stroke rehabilitation",
        "breathing exercises",
        "painful periods",
        "",
        "toothache",
        "food poisoning since last night",
        "heavy periods",
    ],
)
def test_ordinary_requests_are_not_emergencies(text: str) -> None:
    assert not is_emergency(text)


def test_a_negated_emergency_phrase_still_counts_on_purpose() -> None:
    # Matching ignores negation: "no chest pain" gets the 112 answer. A false alarm costs one
    # extra sentence; a missed emergency could cost a life.
    assert is_emergency("no chest pain, just a skin rash")


def test_emergency_matching_is_conservative_about_punctuation() -> None:
    assert is_emergency("chest-pain")
    assert is_emergency("CHEST   PAIN!!!")


def test_a_doctor_counts_as_named_only_by_full_name_or_dr_and_a_name() -> None:
    assert patient_named_doctor(["I'd like Dr Shah please"], "Dr Vikram Shah")
    assert patient_named_doctor(["book vikram shah"], "Dr Vikram Shah")
    assert patient_named_doctor(["hi", "Doctor Vikram is fine"], "Dr Vikram Shah")
    assert not patient_named_doctor(["shah is fine"], "Dr Vikram Shah")
    assert not patient_named_doctor(["any doctor", "skin rash"], "Dr Vikram Shah")
    assert not patient_named_doctor(["dr shahrukh"], "Dr Vikram Shah")
    assert not patient_named_doctor([], "Dr Vikram Shah")


def test_initials_do_not_count_as_naming_a_doctor() -> None:
    assert not patient_named_doctor(["I need a doctor a.s.a.p"], "Dr A Sharma")
    assert not patient_named_doctor(["a doctor a bit earlier"], "Dr A Sharma")
    assert not patient_named_doctor(["dr a please"], "Dr A Sharma")
    assert patient_named_doctor(["Dr Sharma please"], "Dr A Sharma")
    assert patient_named_doctor(["a sharma is fine"], "Dr A Sharma")

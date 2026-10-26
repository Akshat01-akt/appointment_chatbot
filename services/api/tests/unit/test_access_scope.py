import uuid

from app.services.access import AccessScope

A, B, LOC1, LOC2 = (uuid.uuid4() for _ in range(4))


def test_unrestricted_allows_anything() -> None:
    scope = AccessScope(staff_ids=None, location_ids=None, own_staff_id=None)
    assert scope.is_unrestricted
    assert (
        scope.allows_staff(A) and scope.allows_location(LOC1) and scope.allows_appointment(A, LOC1)
    )


def test_empty_staff_ids_allows_nothing() -> None:
    scope = AccessScope(staff_ids=frozenset(), location_ids=None, own_staff_id=None)
    assert not scope.is_unrestricted
    assert not scope.allows_staff(A)
    assert not scope.allows_appointment(A, LOC1)


def test_receptionist_needs_both_staff_and_location() -> None:
    scope = AccessScope(frozenset({A}), frozenset({LOC1}), None)
    assert scope.allows_appointment(A, LOC1)
    assert not scope.allows_appointment(B, LOC1)
    assert not scope.allows_appointment(A, LOC2)


def test_doctor_allows_own_at_any_location() -> None:
    scope = AccessScope(frozenset({A}), None, A)
    assert scope.allows_appointment(A, LOC1) and scope.allows_appointment(A, LOC2)
    assert not scope.allows_appointment(B, LOC1)

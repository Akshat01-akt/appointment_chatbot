import pytest

from app.core.permissions import Permission, Role, has_permission


def _holds(role: Role) -> set[Permission]:
    return {p for p in Permission if has_permission(role, p)}


@pytest.mark.parametrize("role", [Role.OWNER, Role.CLINIC_ADMIN])
def test_owner_and_clinic_admin_have_every_permission(role: Role) -> None:
    assert all(has_permission(role, p) for p in Permission)


def test_receptionist_books_but_cannot_manage_the_team() -> None:
    assert has_permission(Role.RECEPTIONIST, Permission.APPOINTMENTS_WRITE)
    assert has_permission(Role.RECEPTIONIST, Permission.CUSTOMERS_READ)
    assert has_permission(Role.RECEPTIONIST, Permission.CONVERSATIONS_WRITE)
    assert not has_permission(Role.RECEPTIONIST, Permission.STAFF_WRITE)
    assert not has_permission(Role.RECEPTIONIST, Permission.MEMBERS_INVITE)
    assert not has_permission(Role.RECEPTIONIST, Permission.ACCESS_MANAGE)


def test_doctor_edits_only_own_schedule() -> None:
    assert has_permission(Role.DOCTOR, Permission.STAFF_WRITE_OWN)
    assert has_permission(Role.DOCTOR, Permission.APPOINTMENTS_WRITE)
    assert not has_permission(Role.DOCTOR, Permission.STAFF_WRITE)
    assert not has_permission(Role.DOCTOR, Permission.MEMBERS_READ)
    assert not has_permission(Role.DOCTOR, Permission.AUDIT_READ)


def test_branch_admin_runs_a_branch_but_not_the_clinic() -> None:
    for p in (
        Permission.STAFF_WRITE,
        Permission.MEMBERS_INVITE,
        Permission.ACCESS_MANAGE,
        Permission.MEMBERS_READ,
    ):
        assert has_permission(Role.BRANCH_ADMIN, p)
    for p in (Permission.ORGANIZATION_WRITE, Permission.LOCATIONS_WRITE, Permission.AUDIT_READ):
        assert not has_permission(Role.BRANCH_ADMIN, p)


def test_only_owner_and_clinic_admin_read_the_audit_log() -> None:
    holders = {r for r in Role if has_permission(r, Permission.AUDIT_READ)}
    assert holders == {Role.OWNER, Role.CLINIC_ADMIN}

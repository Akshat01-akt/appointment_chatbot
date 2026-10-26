import pytest

from app.core.permissions import Permission, Role, has_permission


@pytest.mark.parametrize("role", [Role.OWNER, Role.ADMIN])
def test_owner_and_admin_have_every_permission(role: Role) -> None:
    assert all(has_permission(role, p) for p in Permission)


def test_staff_is_read_only() -> None:
    assert has_permission(Role.STAFF, Permission.LOCATIONS_READ)
    assert not has_permission(Role.STAFF, Permission.LOCATIONS_WRITE)
    assert not has_permission(Role.STAFF, Permission.MEMBERS_INVITE)
    assert not has_permission(Role.STAFF, Permission.MEMBERS_READ)


def test_manager_can_see_team_but_not_change_it() -> None:
    assert has_permission(Role.RECEPTIONIST_MANAGER, Permission.MEMBERS_READ)
    assert not has_permission(Role.RECEPTIONIST_MANAGER, Permission.MEMBERS_INVITE)
    assert not has_permission(Role.RECEPTIONIST_MANAGER, Permission.ORGANIZATION_WRITE)

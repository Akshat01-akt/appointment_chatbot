from enum import StrEnum


class Role(StrEnum):
    OWNER = "owner"
    CLINIC_ADMIN = "clinic_admin"
    BRANCH_ADMIN = "branch_admin"
    DOCTOR = "doctor"
    RECEPTIONIST = "receptionist"


class Permission(StrEnum):
    ORGANIZATION_READ = "organization:read"
    ORGANIZATION_WRITE = "organization:write"
    MEMBERS_READ = "members:read"
    MEMBERS_INVITE = "members:invite"
    LOCATIONS_READ = "locations:read"
    LOCATIONS_WRITE = "locations:write"
    SERVICES_READ = "services:read"
    SERVICES_WRITE = "services:write"
    STAFF_READ = "staff:read"
    STAFF_WRITE = "staff:write"
    APPOINTMENTS_READ = "appointments:read"
    APPOINTMENTS_WRITE = "appointments:write"
    CUSTOMERS_READ = "customers:read"
    KNOWLEDGE_READ = "knowledge:read"
    KNOWLEDGE_WRITE = "knowledge:write"
    RECEPTIONIST_READ = "receptionist:read"
    RECEPTIONIST_WRITE = "receptionist:write"
    CONVERSATIONS_READ = "conversations:read"
    CONVERSATIONS_WRITE = "conversations:write"
    ACCESS_MANAGE = "access:manage"  # links, grants, branch assignments, role changes
    AUDIT_READ = "audit:read"
    STAFF_WRITE_OWN = "staff:write_own"
    MASTERS_WRITE = "masters:write"  # a clinic's own specialties and qualifications


_ALL = frozenset(Permission)

ROLE_PERMISSIONS: dict[Role, frozenset[Permission]] = {
    Role.OWNER: _ALL,
    Role.CLINIC_ADMIN: _ALL,
    Role.BRANCH_ADMIN: frozenset(
        {
            Permission.ORGANIZATION_READ,
            Permission.MEMBERS_READ,
            Permission.MEMBERS_INVITE,
            Permission.LOCATIONS_READ,
            Permission.SERVICES_READ,
            Permission.STAFF_READ,
            Permission.STAFF_WRITE,
            Permission.APPOINTMENTS_READ,
            Permission.APPOINTMENTS_WRITE,
            Permission.CUSTOMERS_READ,
            Permission.KNOWLEDGE_READ,
            Permission.KNOWLEDGE_WRITE,
            Permission.RECEPTIONIST_READ,
            Permission.CONVERSATIONS_READ,
            Permission.CONVERSATIONS_WRITE,
            Permission.ACCESS_MANAGE,
        }
    ),
    Role.DOCTOR: frozenset(
        {
            Permission.ORGANIZATION_READ,
            Permission.LOCATIONS_READ,
            Permission.SERVICES_READ,
            Permission.STAFF_READ,
            Permission.APPOINTMENTS_READ,
            Permission.APPOINTMENTS_WRITE,
            Permission.STAFF_WRITE_OWN,
        }
    ),
    Role.RECEPTIONIST: frozenset(
        {
            Permission.ORGANIZATION_READ,
            Permission.LOCATIONS_READ,
            Permission.SERVICES_READ,
            Permission.STAFF_READ,
            Permission.APPOINTMENTS_READ,
            Permission.APPOINTMENTS_WRITE,
            Permission.CUSTOMERS_READ,
            Permission.CONVERSATIONS_READ,
            Permission.CONVERSATIONS_WRITE,
        }
    ),
}


def has_permission(role: Role, permission: Permission) -> bool:
    return permission in ROLE_PERMISSIONS[role]


_BRANCH_ADMIN_MANAGES = frozenset({Role.DOCTOR, Role.RECEPTIONIST})


def may_assign(actor: Role, role: Role) -> bool:
    """Whether `actor` may give someone `role` (by invitation or role change)."""
    if actor == Role.OWNER:
        return True
    if actor == Role.CLINIC_ADMIN:
        return role != Role.OWNER
    if actor == Role.BRANCH_ADMIN:
        return role in _BRANCH_ADMIN_MANAGES
    return False


def may_manage(actor: Role, target: Role) -> bool:
    """Whether `actor` may change the role or access of someone who currently holds `target`."""
    return may_assign(actor, target)

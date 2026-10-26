from enum import StrEnum


class Role(StrEnum):
    OWNER = "owner"
    ADMIN = "admin"
    RECEPTIONIST_MANAGER = "receptionist_manager"
    STAFF = "staff"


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


_ALL = frozenset(Permission)

ROLE_PERMISSIONS: dict[Role, frozenset[Permission]] = {
    Role.OWNER: _ALL,
    Role.ADMIN: _ALL,
    Role.RECEPTIONIST_MANAGER: frozenset(
        {
            Permission.ORGANIZATION_READ,
            Permission.MEMBERS_READ,
            Permission.LOCATIONS_READ,
            Permission.SERVICES_READ,
            Permission.STAFF_READ,
            Permission.APPOINTMENTS_READ,
            Permission.APPOINTMENTS_WRITE,
            Permission.CUSTOMERS_READ,
            Permission.KNOWLEDGE_READ,
            Permission.KNOWLEDGE_WRITE,
            Permission.RECEPTIONIST_READ,
            Permission.CONVERSATIONS_READ,
            Permission.CONVERSATIONS_WRITE,
        }
    ),
    # Read-only. Not yet limited to the staff member's own calendar (needs a user<->staff link).
    Role.STAFF: frozenset(
        {
            Permission.ORGANIZATION_READ,
            Permission.LOCATIONS_READ,
            Permission.SERVICES_READ,
            Permission.STAFF_READ,
            Permission.APPOINTMENTS_READ,
        }
    ),
}


def has_permission(role: Role, permission: Permission) -> bool:
    return permission in ROLE_PERMISSIONS[role]

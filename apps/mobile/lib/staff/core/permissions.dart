/// A clinic member's role, as the API names them.
enum Role {
  owner('owner', 'Owner'),
  clinicAdmin('clinic_admin', 'Clinic admin'),
  branchAdmin('branch_admin', 'Branch admin'),
  doctor('doctor', 'Doctor'),
  receptionist('receptionist', 'Receptionist');

  const Role(this.api, this.label);

  final String api;
  final String label;

  static Role? parse(String? value) {
    for (final r in values) {
      if (r.api == value) return r;
    }
    return null;
  }
}

/// Every permission the API checks. This is a copy of the backend's list (`app/core/permissions.py`), so the app
/// can hide what a role may not open or change. The API still decides; this only keeps the UI honest.
enum Permission {
  organizationRead,
  organizationWrite,
  membersRead,
  membersInvite,
  locationsRead,
  locationsWrite,
  servicesRead,
  servicesWrite,
  staffRead,
  staffWrite,
  appointmentsRead,
  appointmentsWrite,
  customersRead,
  knowledgeRead,
  knowledgeWrite,
  receptionistRead,
  receptionistWrite,
  conversationsRead,
  conversationsWrite,
  accessManage,
  auditRead,
  staffWriteOwn,
  mastersWrite,
}

const _branchAdmin = {
  Permission.organizationRead,
  Permission.membersRead,
  Permission.membersInvite,
  Permission.locationsRead,
  Permission.servicesRead,
  Permission.staffRead,
  Permission.staffWrite,
  Permission.appointmentsRead,
  Permission.appointmentsWrite,
  Permission.customersRead,
  Permission.knowledgeRead,
  Permission.knowledgeWrite,
  Permission.receptionistRead,
  Permission.conversationsRead,
  Permission.conversationsWrite,
  Permission.accessManage,
};

const _doctor = {
  Permission.organizationRead,
  Permission.locationsRead,
  Permission.servicesRead,
  Permission.staffRead,
  Permission.appointmentsRead,
  Permission.appointmentsWrite,
  Permission.staffWriteOwn,
};

const _receptionist = {
  Permission.organizationRead,
  Permission.locationsRead,
  Permission.servicesRead,
  Permission.staffRead,
  Permission.appointmentsRead,
  Permission.appointmentsWrite,
  Permission.customersRead,
  Permission.conversationsRead,
  Permission.conversationsWrite,
};

final rolePermissions = <Role, Set<Permission>>{
  Role.owner: Permission.values.toSet(),
  Role.clinicAdmin: Permission.values.toSet(),
  Role.branchAdmin: _branchAdmin,
  Role.doctor: _doctor,
  Role.receptionist: _receptionist,
};

bool hasPermission(Role? role, Permission permission) => role != null && rolePermissions[role]!.contains(permission);

/// The parts of the clinic a role may change (the write permission behind each).
enum Area { organization, locations, services, staff, masters, appointments, receptionist, knowledge, conversations, members }

const _writePermission = <Area, Permission>{
  Area.organization: Permission.organizationWrite,
  Area.locations: Permission.locationsWrite,
  Area.services: Permission.servicesWrite,
  Area.staff: Permission.staffWrite,
  Area.masters: Permission.mastersWrite,
  Area.appointments: Permission.appointmentsWrite,
  Area.receptionist: Permission.receptionistWrite,
  Area.knowledge: Permission.knowledgeWrite,
  Area.conversations: Permission.conversationsWrite,
  Area.members: Permission.membersInvite,
};

bool canWrite(Role? role, Area area) => hasPermission(role, _writePermission[area]!);

/// Which roles an actor may hand out (and whose access they may change). Mirrors the backend's `may_assign`.
bool canAssign(Role? actor, Role role) => switch (actor) {
      Role.owner => true,
      Role.clinicAdmin => role != Role.owner,
      Role.branchAdmin => role == Role.doctor || role == Role.receptionist,
      _ => false,
    };

/// Roles an actor may choose when inviting someone.
List<Role> assignableRoles(Role? actor) => [for (final r in Role.values) if (canAssign(actor, r)) r];

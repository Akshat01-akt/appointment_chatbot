import '../../core/permissions.dart';

class StaffUser {
  const StaffUser({required this.id, required this.email, required this.fullName, required this.emailVerified, required this.isPlatformAdmin});

  factory StaffUser.fromJson(Map<String, dynamic> j) => StaffUser(
        id: j['id'] as String,
        email: j['email'] as String,
        fullName: j['full_name'] as String,
        emailVerified: j['email_verified'] as bool,
        isPlatformAdmin: j['is_platform_admin'] as bool? ?? false,
      );

  final String id;
  final String email;
  final String fullName;
  final bool emailVerified;
  final bool isPlatformAdmin;
}

/// A person's place in one clinic.
class Membership {
  const Membership({required this.organizationId, required this.organizationName, required this.organizationSlug, required this.role});

  factory Membership.fromJson(Map<String, dynamic> j) => Membership(
        organizationId: j['organization_id'] as String,
        organizationName: j['organization_name'] as String,
        organizationSlug: j['organization_slug'] as String,
        role: Role.parse(j['role'] as String?) ?? Role.receptionist, // an unknown role gets the least access
      );

  final String organizationId;
  final String organizationName;
  final String organizationSlug;
  final Role role;
}

class Me {
  const Me({required this.user, required this.memberships});

  factory Me.fromJson(Map<String, dynamic> j) => Me(
        user: StaffUser.fromJson(j['user'] as Map<String, dynamic>),
        memberships: [for (final m in j['memberships'] as List) Membership.fromJson(m as Map<String, dynamic>)],
      );

  final StaffUser user;
  final List<Membership> memberships;
}

class Organization {
  const Organization({required this.id, required this.name, required this.slug, required this.timezone, required this.industry});

  factory Organization.fromJson(Map<String, dynamic> j) => Organization(
        id: j['id'] as String,
        name: j['name'] as String,
        slug: j['slug'] as String,
        timezone: j['timezone'] as String,
        industry: j['industry'] as String?,
      );

  final String id;
  final String name;
  final String slug;
  final String timezone;
  final String? industry;
}

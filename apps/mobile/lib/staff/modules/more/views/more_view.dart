import 'package:flutter/material.dart';
import 'package:get/get.dart';

import '../../../../app/core/theme.dart';
import '../../../../app/widgets/cards.dart';
import '../../../core/permissions.dart';
import '../../../routes/staff_routes.dart';
import '../../../services/auth_service.dart';

class MoreEntry {
  const MoreEntry({required this.label, required this.hint, required this.icon, required this.route, required this.permission});

  final String label;
  final String hint;
  final IconData icon;
  final String route;

  /// What the role must be allowed to read for this screen to open at all.
  final Permission permission;
}

/// Everything beyond the four main tabs. An entry shows only if the role may read what it opens, so nobody is
/// sent to a screen the API would refuse.
const moreEntries = [
  MoreEntry(label: 'Calls', hint: 'Phone numbers and the call log', icon: Icons.call_rounded, route: StaffRoutes.calls, permission: Permission.conversationsRead),
  MoreEntry(label: 'Services', hint: 'What customers can book', icon: Icons.medical_services_rounded, route: StaffRoutes.services, permission: Permission.servicesRead),
  MoreEntry(label: 'Staff', hint: 'Doctors, hours and time off', icon: Icons.groups_rounded, route: StaffRoutes.staff, permission: Permission.staffRead),
  MoreEntry(label: 'Receptionist', hint: 'How it talks, publish, try it', icon: Icons.support_agent_rounded, route: StaffRoutes.receptionist, permission: Permission.receptionistRead),
  MoreEntry(label: 'Knowledge', hint: 'What the receptionist knows', icon: Icons.menu_book_rounded, route: StaffRoutes.knowledge, permission: Permission.knowledgeRead),
  MoreEntry(label: 'Settings', hint: 'Business, team and locations', icon: Icons.settings_rounded, route: StaffRoutes.settings, permission: Permission.organizationRead),
];

List<MoreEntry> entriesFor(Role? role) => [for (final e in moreEntries) if (hasPermission(role, e.permission)) e];

class MoreView extends StatelessWidget {
  const MoreView({super.key});

  @override
  Widget build(BuildContext context) {
    final t = context.t;
    final entries = entriesFor(Get.find<AuthService>().role);
    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        for (final (i, e) in entries.indexed)
          Reveal(
            index: i,
            child: Padding(
              padding: const EdgeInsets.only(bottom: 10),
              child: TiltCard(
                maxDegrees: 3,
                child: GestureDetector(
                  key: Key('more-${e.label}'),
                  onTap: () => Get.toNamed<void>(e.route),
                  child: GlassCard(
                    padding: const EdgeInsets.all(14),
                    radius: 18,
                    child: Row(
                      children: [
                        CircleAvatar(backgroundColor: t.bookedSoft, child: Icon(e.icon, color: t.booked)),
                        const SizedBox(width: 14),
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [Text(e.label, style: const TextStyle(fontWeight: FontWeight.w800)), Text(e.hint, style: TextStyle(color: t.slate, fontSize: 13))],
                          ),
                        ),
                        Icon(Icons.chevron_right_rounded, color: t.slate),
                      ],
                    ),
                  ),
                ),
              ),
            ),
          ),
      ],
    );
  }
}

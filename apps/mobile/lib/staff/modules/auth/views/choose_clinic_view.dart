import 'package:flutter/material.dart';
import 'package:get/get.dart';

import '../../../../app/core/theme.dart';
import '../../../widgets/forms.dart';
import '../controllers/choose_clinic_controller.dart';

class ChooseClinicView extends GetView<ChooseClinicController> {
  const ChooseClinicView({super.key});

  @override
  Widget build(BuildContext context) {
    final t = context.t;
    return AuthFrame(
      title: 'Choose a clinic',
      subtitle: 'You belong to more than one. Pick the one to work in. You can switch later from the menu.',
      footer: TextButton(onPressed: controller.signOut, child: const Text('Sign out')),
      child: Column(
        children: [
          for (final m in controller.memberships)
            ListTile(
              key: Key('clinic-${m.organizationId}'),
              contentPadding: EdgeInsets.zero,
              onTap: () => controller.choose(m),
              leading: CircleAvatar(backgroundColor: t.bookedSoft, child: Text(m.organizationName.characters.first.toUpperCase(), style: TextStyle(color: t.booked, fontWeight: FontWeight.w800))),
              title: Text(m.organizationName, style: const TextStyle(fontWeight: FontWeight.w700)),
              subtitle: Text(m.role.label),
              trailing: const Icon(Icons.chevron_right_rounded),
            ),
        ],
      ),
    );
  }
}

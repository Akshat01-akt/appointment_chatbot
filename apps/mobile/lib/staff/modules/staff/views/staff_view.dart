import 'package:flutter/material.dart';
import 'package:get/get.dart';

import '../../../../app/core/theme.dart';
import '../../../../app/widgets/cards.dart';
import '../../../routes/staff_routes.dart';
import '../controllers/staff_controller.dart';

class StaffView extends GetView<StaffController> {
  const StaffView({super.key});

  @override
  Widget build(BuildContext context) {
    final t = context.t;
    return Scaffold(
      appBar: AppBar(backgroundColor: t.surface.withValues(alpha: 0.7), scrolledUnderElevation: 0, title: const Text('Staff', style: TextStyle(fontWeight: FontWeight.w800))),
      floatingActionButton: controller.canEdit
          ? FloatingActionButton.extended(key: const Key('add-staff'), onPressed: () => Get.toNamed<void>(StaffRoutes.staffForm), icon: const Icon(Icons.person_add_alt_1_rounded), label: const Text('Add a staff member'))
          : null,
      body: Obx(() {
        if (controller.loading.value && controller.items.isEmpty) return const Center(child: CircularProgressIndicator());
        return RefreshIndicator(
          onRefresh: controller.load,
          child: ListView(
            physics: const AlwaysScrollableScrollPhysics(),
            padding: EdgeInsets.fromLTRB(16, 12, 16, 100 + MediaQuery.paddingOf(context).bottom),
            children: [
              Text('Who customers can book with, and when they work.', style: TextStyle(color: t.slate)),
              if (controller.error.value != null) Padding(padding: const EdgeInsets.only(top: 8), child: Text(controller.error.value!, style: TextStyle(color: t.danger))),
              const SizedBox(height: 12),
              if (controller.items.isEmpty && !controller.loading.value)
                GlassCard(child: Text('No staff yet. Add the people customers can book, then set their hours.', style: TextStyle(color: t.slate))),
              for (final (i, s) in controller.items.indexed)
                Reveal(
                  index: i,
                  child: Padding(
                    padding: const EdgeInsets.only(bottom: 10),
                    child: TiltCard(
                      maxDegrees: 3,
                      child: GestureDetector(
                        key: Key('staff-${s.id}'),
                        onTap: () async {
                          await Get.toNamed<void>(StaffRoutes.staffDetail, arguments: s);
                          controller.load();
                        },
                        child: GlassCard(
                          padding: const EdgeInsets.all(14),
                          radius: 18,
                          child: Row(
                            children: [
                              CircleAvatar(
                                backgroundColor: s.isActive ? t.booked : t.line,
                                child: Text(s.initials, style: TextStyle(color: s.isActive ? t.onBtn : t.slate, fontWeight: FontWeight.w800)),
                              ),
                              const SizedBox(width: 12),
                              Expanded(
                                child: Column(
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  children: [
                                    Text('${s.name}${s.isActive ? '' : ' (inactive)'}', style: const TextStyle(fontWeight: FontWeight.w700)),
                                    Text(controller.offered(s), style: TextStyle(color: t.slate, fontSize: 13)),
                                  ],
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
              if (!controller.canEdit) Padding(padding: const EdgeInsets.only(top: 8), child: Text('Only owners and admins can change staff and schedules.', style: TextStyle(color: t.slate, fontSize: 13))),
            ],
          ),
        );
      }),
    );
  }
}

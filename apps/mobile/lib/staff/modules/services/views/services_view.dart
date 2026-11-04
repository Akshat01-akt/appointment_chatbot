import 'package:flutter/material.dart';
import 'package:get/get.dart';

import '../../../../app/core/theme.dart';
import '../../../../app/core/time.dart';
import '../../../../app/widgets/cards.dart';
import '../../../routes/staff_routes.dart';
import '../controllers/services_controller.dart';

class ServicesView extends GetView<ServicesController> {
  const ServicesView({super.key});

  @override
  Widget build(BuildContext context) {
    final t = context.t;
    return Scaffold(
      appBar: AppBar(backgroundColor: t.surface.withValues(alpha: 0.7), scrolledUnderElevation: 0, title: const Text('Services', style: TextStyle(fontWeight: FontWeight.w800))),
      floatingActionButton: controller.canEdit
          ? FloatingActionButton.extended(key: const Key('add-service'), onPressed: () => Get.toNamed<void>(StaffRoutes.serviceForm), icon: const Icon(Icons.add_rounded), label: const Text('Add a service'))
          : null,
      body: Obx(() {
        if (controller.loading.value && controller.items.isEmpty) return const Center(child: CircularProgressIndicator());
        return RefreshIndicator(
          onRefresh: controller.load,
          child: ListView(
            physics: const AlwaysScrollableScrollPhysics(),
            padding: EdgeInsets.fromLTRB(16, 12, 16, 100 + MediaQuery.paddingOf(context).bottom),
            children: [
              Text('What customers can book, and the rules for each.', style: TextStyle(color: t.slate)),
              if (controller.error.value != null) Padding(padding: const EdgeInsets.only(top: 8), child: Text(controller.error.value!, style: TextStyle(color: t.danger))),
              const SizedBox(height: 12),
              if (controller.items.isEmpty && !controller.loading.value)
                GlassCard(child: Text('No services yet. Add the first thing customers can book.', style: TextStyle(color: t.slate))),
              for (final (i, s) in controller.items.indexed)
                Reveal(
                  index: i,
                  child: Padding(
                    padding: const EdgeInsets.only(bottom: 10),
                    child: TiltCard(
                      maxDegrees: 3,
                      child: GlassCard(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Row(
                              children: [
                                Expanded(child: Text(s.name, style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 16))),
                                Container(
                                  padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                                  decoration: BoxDecoration(color: s.isActive ? t.bookedSoft : t.line.withValues(alpha: 0.5), borderRadius: BorderRadius.circular(20)),
                                  child: Text(s.isActive ? 'Bookable' : 'Not bookable', style: TextStyle(fontSize: 12, fontWeight: FontWeight.w700, color: s.isActive ? t.booked : t.slate)),
                                ),
                              ],
                            ),
                            const SizedBox(height: 6),
                            Text('${s.durationMinutes} min · buffers ${s.bufferBefore}/${s.bufferAfter} min · ${formatPrice(s.priceMinor, s.currency)}', style: TextStyle(color: t.slate, fontSize: 13)),
                            if (controller.canEdit) ...[
                              const SizedBox(height: 10),
                              Wrap(
                                spacing: 8,
                                children: [
                                  OutlinedButton(onPressed: () => Get.toNamed<void>(StaffRoutes.serviceForm, arguments: s), style: OutlinedButton.styleFrom(minimumSize: const Size(0, 38)), child: const Text('Edit')),
                                  OutlinedButton(onPressed: () => controller.toggle(s), style: OutlinedButton.styleFrom(minimumSize: const Size(0, 38)), child: Text(s.isActive ? 'Deactivate' : 'Activate')),
                                  OutlinedButton(onPressed: () => controller.remove(s), style: OutlinedButton.styleFrom(minimumSize: const Size(0, 38), foregroundColor: t.danger), child: const Text('Delete')),
                                ],
                              ),
                            ],
                          ],
                        ),
                      ),
                    ),
                  ),
                ),
              if (!controller.canEdit) Padding(padding: const EdgeInsets.only(top: 8), child: Text('Only owners and admins can change services.', style: TextStyle(color: t.slate, fontSize: 13))),
            ],
          ),
        );
      }),
    );
  }
}

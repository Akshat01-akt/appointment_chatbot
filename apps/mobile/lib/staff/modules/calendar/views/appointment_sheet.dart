import 'package:flutter/material.dart';
import 'package:get/get.dart';

import '../../../../app/core/theme.dart';
import '../../../../app/core/time.dart';
import '../../../../app/widgets/cards.dart';
import '../../../../app/widgets/slot_pickers.dart';
import '../controllers/calendar_controller.dart';

class AppointmentSheet extends GetView<AppointmentSheetController> {
  const AppointmentSheet({super.key});

  @override
  Widget build(BuildContext context) {
    final t = context.t;
    final a = controller.appointment;
    return SheetFrame(
      child: SingleChildScrollView(
        child: Obx(
          () => AnimatedSize(
            duration: const Duration(milliseconds: 250),
            curve: Curves.easeOutCubic,
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Text(a.customerName, style: Theme.of(context).textTheme.titleLarge?.copyWith(fontWeight: FontWeight.w800)),
                const SizedBox(height: 4),
                Text('${a.serviceName} with ${a.staffName}', style: TextStyle(color: t.slate)),
                const SizedBox(height: 4),
                Text(formatDateTime(a.startAt, controller.zone), style: const TextStyle(fontWeight: FontWeight.w700)),
                if (a.customerEmail != null) Padding(padding: const EdgeInsets.only(top: 4), child: Text(a.customerEmail!, style: TextStyle(color: t.slate))),
                if (a.notes != null && a.notes!.isNotEmpty) Padding(padding: const EdgeInsets.only(top: 8), child: Text('Notes: ${a.notes}')),
                const SizedBox(height: 14),
                if (controller.moving.value) ...[
                  Text('Pick a new time', style: TextStyle(fontWeight: FontWeight.w700, color: t.slate)),
                  DayStrip(days: controller.days, selected: controller.day.value, isOpen: (_) => true, onSelect: controller.pickDay),
                  if (controller.day.value != null)
                    TimeGrid(slots: controller.slots.value, zone: controller.zone, selected: controller.chosen.value?.startAt, onSelect: (s) => controller.chosen.value = s)
                  else
                    Text('Pick a day to see the times.', textAlign: TextAlign.center, style: TextStyle(color: t.slate)),
                ],
                if (controller.error.value != null) Padding(padding: const EdgeInsets.only(top: 10), child: Text(controller.error.value!, style: TextStyle(color: t.danger))),
                const SizedBox(height: 16),
                if (controller.moving.value)
                  FilledButton(
                    onPressed: controller.chosen.value == null || controller.busy.value ? null : controller.confirmMove,
                    child: controller.busy.value
                        ? const SizedBox(width: 20, height: 20, child: CircularProgressIndicator(strokeWidth: 2.5))
                        : Text(controller.chosen.value == null ? 'Choose a time' : 'Move to ${formatDateTime(controller.chosen.value!.startAt, controller.zone)}'),
                  )
                else if (controller.canEdit && a.isConfirmed) ...[
                  FilledButton(onPressed: controller.startMoving, child: const Text('Reschedule')),
                  const SizedBox(height: 8),
                  OutlinedButton(onPressed: controller.busy.value ? null : controller.cancel, style: OutlinedButton.styleFrom(foregroundColor: t.danger), child: const Text('Cancel appointment')),
                ] else if (!controller.canEdit)
                  Text('Your role can view appointments but not change them.', textAlign: TextAlign.center, style: TextStyle(color: t.slate, fontSize: 13)),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

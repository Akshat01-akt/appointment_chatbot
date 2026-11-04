import 'package:flutter/material.dart';
import 'package:get/get.dart';

import '../../../core/theme.dart';
import '../../../core/time.dart';
import '../../../widgets/cards.dart';
import '../../../widgets/slot_pickers.dart';
import '../controllers/reschedule_controller.dart';

class RescheduleSheet extends GetView<RescheduleController> {
  const RescheduleSheet({super.key});

  @override
  Widget build(BuildContext context) {
    final t = context.t;
    return SheetFrame(
      child: SingleChildScrollView(
        child: Obx(
          () => Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Text('Pick a new time', style: Theme.of(context).textTheme.titleLarge?.copyWith(fontWeight: FontWeight.w800)),
              const SizedBox(height: 4),
              Text('${controller.visit.serviceName} with ${controller.visit.doctorName}', style: TextStyle(color: t.slate)),
              const SizedBox(height: 12),
              DayStrip(days: controller.days, selected: controller.day.value, isOpen: controller.isOpen, onSelect: controller.pickDay),
              if (controller.day.value != null)
                TimeGrid(slots: controller.slots.value, zone: controller.zone, selected: controller.chosen.value?.startAt, onSelect: (s) => controller.chosen.value = s)
              else
                Text('Pick a day to see the times.', textAlign: TextAlign.center, style: TextStyle(color: t.slate)),
              if (controller.error.value != null) Padding(padding: const EdgeInsets.only(top: 10), child: Text(controller.error.value!, style: TextStyle(color: t.danger))),
              const SizedBox(height: 16),
              FilledButton(
                onPressed: controller.chosen.value == null || controller.busy.value ? null : controller.confirm,
                child: controller.busy.value
                    ? const SizedBox(width: 20, height: 20, child: CircularProgressIndicator(strokeWidth: 2.5))
                    : Text(controller.chosen.value == null ? 'Choose a time' : 'Move to ${formatDateTime(controller.chosen.value!.startAt, controller.zone)}'),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

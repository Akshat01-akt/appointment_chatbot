import 'package:flutter/material.dart';
import 'package:get/get.dart';

import '../../../../app/core/theme.dart';
import '../../../../app/core/time.dart';
import '../../../../app/widgets/cards.dart';
import '../../../widgets/forms.dart';
import '../controllers/staff_detail_controller.dart';

class StaffDetailView extends GetView<StaffDetailController> {
  const StaffDetailView({super.key});

  @override
  Widget build(BuildContext context) {
    final t = context.t;
    final c = controller;
    Widget section(String title, Widget body, {int index = 0}) => Reveal(
          index: index,
          child: Padding(
            padding: const EdgeInsets.only(bottom: 12),
            child: GlassCard(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [Text(title, style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w800)), const SizedBox(height: 10), body],
              ),
            ),
          ),
        );
    return Scaffold(
      appBar: AppBar(backgroundColor: t.surface.withValues(alpha: 0.7), scrolledUnderElevation: 0, title: Obx(() => Text(c.member.value.name, style: const TextStyle(fontWeight: FontWeight.w800)))),
      body: Obx(() {
        if (c.loading.value) return const Center(child: CircularProgressIndicator());
        final m = c.member.value;
        return ListView(
          padding: EdgeInsets.fromLTRB(16, 16, 16, 16 + MediaQuery.paddingOf(context).bottom), // clear of the phone's navigation bar
          children: [
            if (c.error.value != null) Padding(padding: const EdgeInsets.only(bottom: 12), child: Text(c.error.value!, style: TextStyle(color: t.danger))),
            section(
              'Services',
              c.services.isEmpty
                  ? Text('Add a service first.', style: TextStyle(color: t.slate))
                  : Wrap(
                      spacing: 8,
                      runSpacing: 4,
                      children: [
                        for (final s in c.services)
                          FilterChip(
                            key: Key('svc-${s.id}'),
                            label: Text(s.name),
                            selected: m.serviceIds.contains(s.id),
                            onSelected: c.canEdit ? (v) => c.toggleService(s, v) : null,
                          ),
                      ],
                    ),
            ),
            section(
              'Specialty',
              DropdownButtonFormField<String?>(
                key: ValueKey('spec-${m.specialtyId}'),
                initialValue: c.specialties.any((s) => s.id == m.specialtyId) ? m.specialtyId : null,
                decoration: const InputDecoration(),
                items: [const DropdownMenuItem<String?>(value: null, child: Text('No specialty')), for (final s in c.specialties) DropdownMenuItem<String?>(value: s.id, child: Text(s.name))],
                onChanged: c.canEdit ? c.setSpecialty : null,
              ),
              index: 1,
            ),
            section(
              'Weekly hours',
              Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  for (var d = 0; d < 7; d++) _Day(controller: c, weekday: d),
                  FormNotice(c.hoursError.value),
                  if (c.canEdit) ...[
                    const SizedBox(height: 8),
                    Row(
                      children: [
                        FilledButton(key: const Key('save-hours'), onPressed: c.saving.value ? null : c.saveHours, style: FilledButton.styleFrom(minimumSize: const Size(0, 44)), child: Text(c.saving.value ? 'Saving…' : 'Save hours')),
                        const SizedBox(width: 12),
                        if (c.hoursSaved.value) Text('Saved', style: TextStyle(color: t.booked, fontWeight: FontWeight.w700)),
                      ],
                    ),
                  ],
                ],
              ),
              index: 2,
            ),
            section(
              'Time off',
              Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  if (c.timeOff.isEmpty) Text('No time off booked.', style: TextStyle(color: t.slate)),
                  for (final off in c.timeOff)
                    ListTile(
                      contentPadding: EdgeInsets.zero,
                      title: Text('${formatDateTime(off.startsAt, c.zone.value)} to ${formatDateTime(off.endsAt, c.zone.value)}', style: const TextStyle(fontSize: 14)),
                      subtitle: off.reason == null ? null : Text(off.reason!),
                      trailing: c.canEdit ? IconButton(tooltip: 'Remove time off', onPressed: () => c.removeTimeOff(off), icon: Icon(Icons.delete_outline_rounded, color: t.danger)) : null,
                    ),
                  if (c.canEdit) OutlinedButton.icon(key: const Key('add-time-off'), onPressed: () => _addTimeOff(context, c), icon: const Icon(Icons.event_busy_rounded), label: const Text('Add time off')),
                ],
              ),
              index: 3,
            ),
            if (c.canEdit)
              Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  OutlinedButton(onPressed: () => c.setActive(!m.isActive), child: Text('${m.isActive ? 'Deactivate' : 'Activate'} ${m.name}')),
                  const SizedBox(height: 8),
                  OutlinedButton(onPressed: c.delete, style: OutlinedButton.styleFrom(foregroundColor: t.danger), child: Text('Delete ${m.name}')),
                  const SizedBox(height: 24),
                ],
              ),
          ],
        );
      }),
    );
  }

  Future<void> _addTimeOff(BuildContext context, StaffDetailController c) async {
    final reason = TextEditingController();
    final go = await Get.dialog<bool>(
      AlertDialog(
        title: const Text('Add time off'),
        content: TextField(controller: reason, decoration: const InputDecoration(labelText: 'Reason (optional)')),
        actions: [
          TextButton(onPressed: () => Get.back<bool>(result: false), child: const Text('Cancel')),
          FilledButton(onPressed: () => Get.back<bool>(result: true), child: const Text('Choose dates')),
        ],
      ),
    );
    if (go == true && context.mounted) await c.addTimeOff(context, reason.text);
    reason.dispose();
  }
}

class _Day extends StatelessWidget {
  const _Day({required this.controller, required this.weekday});

  final StaffDetailController controller;
  final int weekday;

  @override
  Widget build(BuildContext context) {
    final t = context.t;
    final rules = controller.rulesFor(weekday);
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 6),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          SizedBox(width: 44, child: Padding(padding: const EdgeInsets.only(top: 10), child: Text(weekdayShort[weekday], style: const TextStyle(fontWeight: FontWeight.w700)))),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                if (rules.isEmpty) Padding(padding: const EdgeInsets.only(top: 10), child: Text('Not working', style: TextStyle(color: t.slate))),
                for (final r in rules)
                  Row(
                    children: [
                      TextButton(onPressed: controller.canEdit ? () => controller.pickTime(r, start: true, context: context) : null, child: Text(r.start)),
                      const Text('to'),
                      TextButton(onPressed: controller.canEdit ? () => controller.pickTime(r, start: false, context: context) : null, child: Text(r.end)),
                      if (controller.canEdit) IconButton(tooltip: 'Remove hours for ${weekdayName(weekday)}', visualDensity: VisualDensity.compact, onPressed: () => controller.removeRange(r), icon: Icon(Icons.close_rounded, color: t.slate, size: 18)),
                    ],
                  ),
                if (controller.canEdit)
                  TextButton(
                    key: Key('add-hours-$weekday'),
                    style: TextButton.styleFrom(padding: EdgeInsets.zero, minimumSize: const Size(0, 32), alignment: Alignment.centerLeft),
                    onPressed: () => controller.addRange(weekday),
                    child: Text('Add hours for ${weekdayName(weekday)}'),
                  ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

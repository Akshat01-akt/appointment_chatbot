import 'package:flutter/material.dart';
import 'package:get/get.dart';
import 'package:intl/intl.dart';

import '../../../../app/core/scale.dart';
import '../../../../app/core/theme.dart';
import '../../../../app/core/time.dart';
import '../../../../app/widgets/cards.dart';
import '../controllers/calendar_controller.dart';

class CalendarView extends GetView<CalendarController> {
  const CalendarView({super.key});

  @override
  Widget build(BuildContext context) {
    final t = context.t;
    return Obx(() {
      final start = controller.weekStart.value;
      if (start == null) {
        return controller.error.value != null
            ? Center(child: Padding(padding: const EdgeInsets.all(24), child: Text(controller.error.value!, style: TextStyle(color: t.danger))))
            : const Center(child: CircularProgressIndicator());
      }
      final days = controller.weekDays;
      final sel = controller.selected.value;
      final month = DateFormat('MMMM y').format(DateTime(start.year, start.month, start.day));
      final agenda = controller.selectedDay;
      return Column(
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(8, 8, 8, 0),
            child: Row(
              children: [
                IconButton(tooltip: 'Previous week', onPressed: () => controller.shiftWeek(-1), icon: const Icon(Icons.chevron_left_rounded)),
                Expanded(child: Text(month, textAlign: TextAlign.center, style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 16))),
                IconButton(tooltip: 'Next week', onPressed: () => controller.shiftWeek(1), icon: const Icon(Icons.chevron_right_rounded)),
                TextButton(onPressed: controller.goToday, child: const Text('Today')),
              ],
            ),
          ),
          SizedBox(
            height: textScaledHeight(context, 84),
            child: ListView.separated(
              scrollDirection: Axis.horizontal,
              padding: const EdgeInsets.symmetric(horizontal: 12),
              itemCount: 7,
              separatorBuilder: (_, _) => const SizedBox(width: 8),
              itemBuilder: (context, i) {
                final d = days[i];
                final active = d == sel;
                final count = controller.forDay(d).length;
                return GestureDetector(
                  key: Key('day-${d.year}-${d.month}-${d.day}'),
                  onTap: () => controller.selectDay(d),
                  child: AnimatedContainer(
                    duration: const Duration(milliseconds: 200),
                    width: 48,
                    decoration: BoxDecoration(
                      color: active ? t.booked : t.surface,
                      borderRadius: BorderRadius.circular(16),
                      border: Border.all(color: active ? t.booked : (controller.isToday(d) ? t.booked.withValues(alpha: 0.6) : t.line)),
                      boxShadow: active ? [BoxShadow(color: t.booked.withValues(alpha: 0.35), blurRadius: 12, offset: const Offset(0, 5), spreadRadius: -4)] : null,
                    ),
                    child: Column(
                      mainAxisAlignment: MainAxisAlignment.center,
                      children: [
                        Text(weekdayShort[i], style: TextStyle(fontSize: 11, color: active ? t.onBtn : t.slate)),
                        Text('${d.day}', style: TextStyle(fontSize: 18, fontWeight: FontWeight.w800, color: active ? t.onBtn : t.ink)),
                        const SizedBox(height: 2),
                        Container(width: 6, height: 6, decoration: BoxDecoration(shape: BoxShape.circle, color: count == 0 ? Colors.transparent : (active ? t.onBtn : t.booked))),
                      ],
                    ),
                  ),
                );
              },
            ),
          ),
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 4, 16, 0),
            child: Row(
              children: [
                Text('Show', style: TextStyle(color: t.slate)),
                const SizedBox(width: 8),
                Expanded(
                  child: DropdownButton<String>(
                    key: const Key('staff-filter'),
                    isExpanded: true,
                    underline: const SizedBox.shrink(),
                    value: controller.staffFilter.value,
                    onChanged: (v) => controller.setStaff(v ?? 'all'),
                    items: [
                      const DropdownMenuItem(value: 'all', child: Text('Everyone')),
                      for (final s in controller.staff) DropdownMenuItem(value: s.id, child: Text(s.name)),
                    ],
                  ),
                ),
              ],
            ),
          ),
          if (controller.error.value != null)
            Padding(padding: const EdgeInsets.all(12), child: Text(controller.error.value!, style: TextStyle(color: t.danger))),
          Expanded(
            child: RefreshIndicator(
              onRefresh: controller.loadWeek,
              child: controller.loading.value && agenda.isEmpty
                  ? ListView(children: const [SizedBox(height: 120), Center(child: CircularProgressIndicator())])
                  : agenda.isEmpty
                      ? ListView(children: [
                          Padding(
                            padding: const EdgeInsets.all(32),
                            child: Text(controller.canEdit ? 'No appointments this day. Use New appointment to add one.' : 'No appointments this day.', textAlign: TextAlign.center, style: TextStyle(color: t.slate)),
                          ),
                        ])
                      : ListView(
                          padding: const EdgeInsets.fromLTRB(16, 8, 16, 90),
                          children: [
                            for (final (i, a) in agenda.indexed)
                              Reveal(
                                index: i,
                                child: Padding(
                                  padding: const EdgeInsets.only(bottom: 10),
                                  child: TiltCard(
                                    maxDegrees: 3,
                                    child: GestureDetector(
                                      key: Key('appt-${a.id}'),
                                      onTap: () => controller.open(a),
                                      child: GlassCard(
                                        padding: const EdgeInsets.all(14),
                                        radius: 18,
                                        child: Row(
                                          children: [
                                            Container(width: 4, height: 44, decoration: BoxDecoration(color: t.booked, borderRadius: BorderRadius.circular(2))),
                                            const SizedBox(width: 12),
                                            const SizedBox(width: 4),
                                            IntrinsicWidth(
                                              // As wide as the times need (they grow with the text size), never a fixed 62.
                                              child: Column(
                                                crossAxisAlignment: CrossAxisAlignment.start,
                                                children: [
                                                  Text(formatTime(a.startAt, controller.zone.value), style: const TextStyle(fontWeight: FontWeight.w800)),
                                                  Text(formatTime(a.endAt, controller.zone.value), style: TextStyle(color: t.slate, fontSize: 12)),
                                                ],
                                              ),
                                            ),
                                            const SizedBox(width: 14),
                                            Expanded(
                                              child: Column(
                                                crossAxisAlignment: CrossAxisAlignment.start,
                                                children: [
                                                  Text(a.customerName, style: const TextStyle(fontWeight: FontWeight.w700)),
                                                  Text('${a.serviceName} · ${a.staffName}', style: TextStyle(color: t.slate, fontSize: 13)),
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
                          ],
                        ),
            ),
          ),
        ],
      );
    });
  }
}

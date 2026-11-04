import 'package:flutter/material.dart';

import '../core/scale.dart';
import '../core/theme.dart';
import '../core/time.dart';
import '../data/models/catalog_model.dart';

/// A horizontally scrolling row of days. Days the clinic (or chosen doctor) does not work are disabled.
class DayStrip extends StatelessWidget {
  const DayStrip({super.key, required this.days, required this.selected, required this.isOpen, required this.onSelect});

  final List<Day> days;
  final String? selected;
  final bool Function(int weekday) isOpen;
  final ValueChanged<String> onSelect;

  @override
  Widget build(BuildContext context) {
    final t = context.t;
    return SizedBox(
      height: textScaledHeight(context, 92),
      child: ListView.separated(
        scrollDirection: Axis.horizontal,
        padding: const EdgeInsets.symmetric(vertical: 6),
        itemCount: days.length,
        separatorBuilder: (_, _) => const SizedBox(width: 8),
        itemBuilder: (context, i) {
          final d = days[i];
          final open = isOpen(d.weekday);
          final active = selected == d.ymd;
          final fg = active ? t.onBtn : t.ink;
          return Semantics(
            button: true,
            enabled: open,
            selected: active,
            label: '${d.label} ${d.dayOfMonth} ${d.month}${open ? '' : ', not available'}',
            child: GestureDetector(
              onTap: open ? () => onSelect(d.ymd) : null,
              child: AnimatedContainer(
                duration: const Duration(milliseconds: 200),
                curve: Curves.easeOut,
                width: 62,
                transform: Matrix4.translationValues(0, active ? -3 : 0, 0),
                decoration: BoxDecoration(
                  color: active ? t.booked : (open ? t.surface : Colors.transparent),
                  borderRadius: BorderRadius.circular(18),
                  border: Border.all(color: active ? t.booked : t.line),
                  boxShadow: active ? [BoxShadow(color: t.booked.withValues(alpha: 0.35), blurRadius: 14, offset: const Offset(0, 6), spreadRadius: -4)] : null,
                ),
                child: Opacity(
                  opacity: open ? 1 : 0.45,
                  child: Column(
                    mainAxisAlignment: MainAxisAlignment.center,
                    children: [
                      Text(d.label, style: TextStyle(fontSize: 12, color: active ? t.onBtn : t.slate)),
                      Text('${d.dayOfMonth}', style: TextStyle(fontSize: 21, fontWeight: FontWeight.w800, color: fg)),
                      Text(open ? d.month : 'Off', style: TextStyle(fontSize: 12, color: active ? t.onBtn : t.slate)),
                    ],
                  ),
                ),
              ),
            ),
          );
        },
      ),
    );
  }
}

/// Free times for the chosen day, grouped into morning, afternoon and evening.
class TimeGrid extends StatelessWidget {
  const TimeGrid({super.key, required this.slots, required this.zone, required this.selected, required this.onSelect});

  final AsyncValue2<List<Slot>> slots;
  final String zone;
  final DateTime? selected;
  final ValueChanged<Slot> onSelect;

  @override
  Widget build(BuildContext context) {
    final t = context.t;
    Widget note(String text, {Color? color}) => Container(
          width: double.infinity,
          padding: const EdgeInsets.all(16),
          decoration: BoxDecoration(color: t.bg.withValues(alpha: 0.6), borderRadius: BorderRadius.circular(14)),
          child: Text(text, textAlign: TextAlign.center, style: TextStyle(color: color ?? t.slate)),
        );
    if (slots.loading) return note('Finding free times…');
    if (slots.failed) return note("We couldn't load the times. Pick the day again to retry.", color: t.danger);
    final byStart = <DateTime, Slot>{for (final s in slots.data ?? const <Slot>[]) s.startAt: s};
    final starts = byStart.keys.toList()..sort();
    if (starts.isEmpty) return note('No free times this day. Try another day.');
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        for (final period in Period.values)
          if (starts.any((s) => periodOf(s, zone) == period)) ...[
            Padding(
              padding: const EdgeInsets.only(top: 8, bottom: 8),
              child: Text(periodLabel(period), style: TextStyle(fontWeight: FontWeight.w700, color: t.slate)),
            ),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: [
                for (final s in starts.where((s) => periodOf(s, zone) == period))
                  _TimeChip(
                    label: formatTime(s, zone),
                    active: selected == s,
                    onTap: () => onSelect(byStart[s]!),
                  ),
              ],
            ),
          ],
      ],
    );
  }
}

class _TimeChip extends StatelessWidget {
  const _TimeChip({required this.label, required this.active, required this.onTap});

  final String label;
  final bool active;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final t = context.t;
    return Semantics(
      button: true,
      selected: active,
      child: GestureDetector(
        onTap: onTap,
        child: AnimatedContainer(
          duration: const Duration(milliseconds: 160),
          constraints: const BoxConstraints(minWidth: 88),
          padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 11),
          transform: Matrix4.diagonal3Values(active ? 1.05 : 1, active ? 1.05 : 1, 1),
          transformAlignment: Alignment.center,
          decoration: BoxDecoration(
            color: active ? t.btn : t.surface,
            borderRadius: BorderRadius.circular(14),
            border: Border.all(color: active ? t.btn : t.line),
          ),
          child: Text(label, textAlign: TextAlign.center, style: TextStyle(fontWeight: FontWeight.w600, color: active ? t.onBtn : t.ink)),
        ),
      ),
    );
  }
}

/// A tiny stand-in for AsyncValue so the pickers do not depend on Riverpod and are easy to test.
class AsyncValue2<T> {
  const AsyncValue2({this.data, this.loading = false, this.failed = false});

  final T? data;
  final bool loading;
  final bool failed;
}

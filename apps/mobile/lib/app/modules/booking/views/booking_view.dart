import 'package:flutter/material.dart';
import 'package:get/get.dart';

import '../../../core/theme.dart';
import '../../../core/time.dart';
import '../../../widgets/cards.dart';
import '../../../widgets/slot_pickers.dart';
import '../controllers/booking_controller.dart';
import 'step_card.dart';

class BookingView extends GetView<BookingController> {
  const BookingView({super.key});

  @override
  Widget build(BuildContext context) {
    final t = context.t;
    final c = controller;
    StepStatus state(int i) => c.step.value == i ? StepStatus.active : (c.step.value > i ? StepStatus.done : StepStatus.locked);
    return Scaffold(
      appBar: AppBar(backgroundColor: t.surface.withValues(alpha: 0.7), scrolledUnderElevation: 0, title: const Text('Book your visit', style: TextStyle(fontWeight: FontWeight.w800))),
      body: Obx(() {
        final catalog = c.catalog;
        if (catalog == null) return const Center(child: CircularProgressIndicator());
        return ListView(
          padding: const EdgeInsets.all(16),
          children: [
            StepCard(
              index: 0,
              title: 'What do you need?',
              value: c.service?.name,
              state: state(0),
              onEdit: () => c.goToStep(0),
              child: Column(
                children: [
                  for (final s in catalog.services)
                    _Choice(
                      selected: c.serviceId.value == s.id,
                      onTap: () => c.pickService(s.id),
                      title: s.name,
                      subtitle: s.description,
                      trailing: '${s.durationMinutes} min · ${formatPrice(s.priceMinor, s.currency)}',
                    ),
                ],
              ),
            ),
            StepCard(
              index: 1,
              title: 'Who would you like to see?',
              value: c.doctorLabel,
              state: state(1),
              onEdit: () => c.goToStep(1),
              child: Column(
                children: [
                  _Choice(selected: c.doctorId.value == 'any', onTap: () => c.pickDoctor('any'), title: 'Any available doctor', subtitle: 'The earliest time wins'),
                  for (final d in c.eligible)
                    _Choice(
                      selected: c.doctorId.value == d.id,
                      onTap: () => c.pickDoctor(d.id),
                      title: d.name,
                      subtitle: d.subtitle,
                      footer: Row(children: [
                        for (var i = 0; i < weekdayShort.length; i++)
                          Container(
                            margin: const EdgeInsets.only(right: 4),
                            width: 20,
                            height: 20,
                            alignment: Alignment.center,
                            decoration: BoxDecoration(color: d.workingWeekdays.contains(i) ? t.booked : t.line, borderRadius: BorderRadius.circular(5)),
                            child: Text(weekdayShort[i][0], textScaler: TextScaler.noScaling, style: TextStyle(fontSize: 10, color: d.workingWeekdays.contains(i) ? t.onBtn : t.slate)),
                          ),
                      ]),
                    ),
                ],
              ),
            ),
            StepCard(
              index: 2,
              title: 'Pick a day and time',
              value: c.whenLabel,
              state: state(2),
              onEdit: () => c.goToStep(2),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  DayStrip(days: c.days, selected: c.day.value, isOpen: c.isOpen, onSelect: c.pickDay),
                  if (c.day.value != null)
                    TimeGrid(slots: c.slots.value, zone: c.zone, selected: c.start.value?.startAt, onSelect: c.pickSlot)
                  else
                    Padding(padding: const EdgeInsets.all(12), child: Text('Pick a day to see the times.', style: TextStyle(color: t.slate))),
                ],
              ),
            ),
            StepCard(
              index: 3,
              title: 'Your details',
              value: c.fullName,
              state: state(3),
              onEdit: () => c.goToStep(3),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  if (c.session.signedIn)
                    Container(
                      padding: const EdgeInsets.all(12),
                      decoration: BoxDecoration(color: t.bookedSoft, borderRadius: BorderRadius.circular(14)),
                      child: Text('Signed in as ${c.session.me.value!.email}. Your confirmation will be sent there.'),
                    )
                  else
                    OutlinedButton.icon(onPressed: c.signIn, icon: const Icon(Icons.mail_outline_rounded), label: const Text('Sign in with email to confirm')),
                  const SizedBox(height: 12),
                  TextField(key: const Key('name-field'), controller: c.name, textCapitalization: TextCapitalization.words, decoration: const InputDecoration(labelText: 'Full name')),
                  const SizedBox(height: 12),
                  TextField(controller: c.phone, keyboardType: TextInputType.phone, decoration: const InputDecoration(labelText: 'Phone (optional)', hintText: 'So the clinic can reach you')),
                  CheckboxListTile(
                    key: const Key('consent'),
                    contentPadding: EdgeInsets.zero,
                    controlAffinity: ListTileControlAffinity.leading,
                    value: c.consent.value,
                    onChanged: (v) => c.consent.value = v ?? false,
                    title: Text('You may contact me about this booking.', style: TextStyle(color: t.slate, fontSize: 14)),
                  ),
                ],
              ),
            ),
            const SizedBox(height: 90),
          ],
        );
      }),
      bottomNavigationBar: Obx(() {
        final ready = c.ready;
        final svc = c.service;
        return SafeArea(
          child: Padding(
            padding: const EdgeInsets.fromLTRB(16, 4, 16, 12),
            child: GlassCard(
              highlight: ready,
              padding: const EdgeInsets.all(14),
              child: Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Text(
                    svc == null ? 'Your visit will appear here.' : '${svc.name} · ${c.doctorLabel}${c.whenLabel == null ? '' : ' · ${c.whenLabel}'}',
                    maxLines: 2,
                    overflow: TextOverflow.ellipsis,
                    style: const TextStyle(fontWeight: FontWeight.w600),
                  ),
                  if (c.error.value != null) Padding(padding: const EdgeInsets.only(top: 6), child: Text(c.error.value!, style: TextStyle(color: t.danger, fontSize: 13))),
                  const SizedBox(height: 10),
                  Pressable(
                    child: FilledButton(
                      key: const Key('confirm'),
                      onPressed: ready && !c.busy.value ? c.confirm : null,
                      child: c.busy.value ? const SizedBox(width: 20, height: 20, child: CircularProgressIndicator(strokeWidth: 2.5)) : const Text('Confirm booking'),
                    ),
                  ),
                  if (!ready)
                    Padding(
                      padding: const EdgeInsets.only(top: 6),
                      child: Text('Pick a time, then sign in with your email to confirm.', textAlign: TextAlign.center, style: TextStyle(color: t.slate, fontSize: 12)),
                    ),
                ],
              ),
            ),
          ),
        );
      }),
    );
  }
}

class _Choice extends StatelessWidget {
  const _Choice({required this.selected, required this.onTap, required this.title, this.subtitle, this.trailing, this.footer});

  final bool selected;
  final VoidCallback onTap;
  final String title;
  final String? subtitle;
  final String? trailing;
  final Widget? footer;

  @override
  Widget build(BuildContext context) {
    final t = context.t;
    return Padding(
      padding: const EdgeInsets.only(bottom: 10),
      child: Pressable(
        child: Semantics(
          button: true,
          selected: selected,
          child: GestureDetector(
            onTap: onTap,
            child: AnimatedContainer(
              duration: const Duration(milliseconds: 200),
              padding: const EdgeInsets.all(14),
              decoration: BoxDecoration(
                color: selected ? t.bookedSoft : t.surface,
                borderRadius: BorderRadius.circular(16),
                border: Border.all(color: selected ? t.booked : t.line, width: selected ? 1.6 : 1),
              ),
              child: Row(
                children: [
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(title, style: const TextStyle(fontWeight: FontWeight.w700)),
                        if (subtitle != null && subtitle!.isNotEmpty) Padding(padding: const EdgeInsets.only(top: 2), child: Text(subtitle!, style: TextStyle(color: t.slate, fontSize: 13))),
                        if (trailing != null) Padding(padding: const EdgeInsets.only(top: 6), child: Text(trailing!, style: TextStyle(color: t.slate, fontSize: 13))),
                        if (footer != null) Padding(padding: const EdgeInsets.only(top: 8), child: footer),
                      ],
                    ),
                  ),
                  AnimatedScale(duration: const Duration(milliseconds: 250), curve: Curves.easeOutBack, scale: selected ? 1 : 0, child: Icon(Icons.check_circle_rounded, color: t.booked)),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}

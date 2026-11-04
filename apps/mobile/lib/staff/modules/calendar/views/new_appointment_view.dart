import 'package:flutter/material.dart';
import 'package:get/get.dart';

import '../../../../app/core/theme.dart';
import '../../../../app/widgets/cards.dart';
import '../../../../app/widgets/slot_pickers.dart';
import '../../../widgets/forms.dart';
import '../controllers/new_appointment_controller.dart';

class NewAppointmentView extends GetView<NewAppointmentController> {
  const NewAppointmentView({super.key});

  @override
  Widget build(BuildContext context) {
    final t = context.t;
    final c = controller;
    return Scaffold(
      appBar: AppBar(backgroundColor: t.surface.withValues(alpha: 0.7), scrolledUnderElevation: 0, title: const Text('New appointment', style: TextStyle(fontWeight: FontWeight.w800))),
      body: Obx(() {
        if (c.loading.value) return const Center(child: CircularProgressIndicator());
        return ListView(
          padding: EdgeInsets.fromLTRB(16, 16, 16, 16 + MediaQuery.paddingOf(context).bottom), // clear of the phone's navigation bar
          children: [
            FormNotice(c.error.value),
            GlassCard(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  DropdownButtonFormField<String>(
                    key: const Key('service'),
                    initialValue: c.serviceId.value,
                    decoration: InputDecoration(labelText: 'Service', errorText: c.fieldError('service')),
                    items: [for (final s in c.services) DropdownMenuItem(value: s.id, child: Text('${s.name} · ${s.durationMinutes} min'))],
                    onChanged: c.pickService,
                  ),
                  const SizedBox(height: 14),
                  DropdownButtonFormField<String>(
                    key: ValueKey('doctor-${c.serviceId.value}'),
                    initialValue: c.doctorId.value,
                    decoration: const InputDecoration(labelText: 'Doctor'),
                    items: [
                      const DropdownMenuItem(value: 'any', child: Text('Any available doctor')),
                      for (final s in c.eligible) DropdownMenuItem(value: s.id, child: Text(s.name)),
                    ],
                    onChanged: c.serviceId.value == null ? null : (v) => c.pickDoctor(v ?? 'any'),
                  ),
                  const SizedBox(height: 14),
                  Text('Day and time', style: TextStyle(fontWeight: FontWeight.w700, color: t.slate)),
                  DayStrip(days: c.days, selected: c.day.value, isOpen: (_) => true, onSelect: c.pickDay),
                  if (c.serviceId.value == null)
                    Text('Choose a service to see free times.', style: TextStyle(color: t.slate))
                  else if (c.day.value != null)
                    TimeGrid(slots: c.slots.value, zone: c.zone, selected: c.chosen.value?.startAt, onSelect: (s) => c.chosen.value = s),
                  if (c.fieldError('time') != null) Padding(padding: const EdgeInsets.only(top: 6), child: Text(c.fieldError('time')!, style: TextStyle(color: t.danger, fontSize: 12))),
                ],
              ),
            ),
            const SizedBox(height: 14),
            GlassCard(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  FormInput(key: const Key('name'), label: 'Customer name', controller: c.name, error: c.fieldError('name'), enabled: !c.busy.value, textInputAction: TextInputAction.next),
                  const SizedBox(height: 14),
                  FormInput(key: const Key('email'), label: 'Email (optional)', controller: c.email, keyboard: TextInputType.emailAddress, error: c.fieldError('email'), enabled: !c.busy.value, textInputAction: TextInputAction.next),
                  const SizedBox(height: 14),
                  FormInput(label: 'Phone (optional)', controller: c.phone, keyboard: TextInputType.phone, enabled: !c.busy.value, textInputAction: TextInputAction.next),
                  const SizedBox(height: 14),
                  FormInput(label: 'Notes (optional)', controller: c.notes, maxLines: 3, enabled: !c.busy.value),
                  CheckboxListTile(
                    key: const Key('consent'),
                    contentPadding: EdgeInsets.zero,
                    controlAffinity: ListTileControlAffinity.leading,
                    value: c.consent.value,
                    onChanged: (v) => c.consent.value = v ?? false,
                    title: Text('The customer agrees to be contacted about this appointment', style: TextStyle(color: t.slate, fontSize: 14)),
                    subtitle: c.fieldError('consent') == null ? null : Text(c.fieldError('consent')!, style: TextStyle(color: t.danger, fontSize: 12)),
                  ),
                ],
              ),
            ),
            const SizedBox(height: 16),
            BusyButton(label: 'Book appointment', busy: c.busy.value, onPressed: c.save),
            const SizedBox(height: 24),
          ],
        );
      }),
    );
  }
}

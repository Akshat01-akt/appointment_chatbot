import 'package:flutter/material.dart';
import 'package:get/get.dart';

import '../../../../app/core/theme.dart';
import '../../../../app/widgets/cards.dart';
import '../../../widgets/forms.dart';
import '../controllers/staff_form_controller.dart';

class StaffFormView extends GetView<StaffFormController> {
  const StaffFormView({super.key});

  @override
  Widget build(BuildContext context) {
    final t = context.t;
    final c = controller;
    return Scaffold(
      appBar: AppBar(backgroundColor: t.surface.withValues(alpha: 0.7), scrolledUnderElevation: 0, title: const Text('Add a staff member', style: TextStyle(fontWeight: FontWeight.w800))),
      body: Obx(
        () => ListView(
          padding: EdgeInsets.fromLTRB(16, 16, 16, 16 + MediaQuery.paddingOf(context).bottom), // clear of the phone's navigation bar
          children: [
            GlassCard(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  FormNotice(c.error.value),
                  FormInput(key: const Key('name'), label: 'Name', controller: c.name, error: c.fieldError('name'), enabled: !c.busy.value, textInputAction: TextInputAction.next),
                  const SizedBox(height: 14),
                  FormInput(key: const Key('title'), label: 'Title (optional)', controller: c.title, enabled: !c.busy.value),
                  const SizedBox(height: 14),
                  DropdownButtonFormField<String?>(
                    initialValue: c.specialtyId.value,
                    decoration: const InputDecoration(labelText: 'Specialty (optional)'),
                    items: [const DropdownMenuItem<String?>(value: null, child: Text('No specialty')), for (final s in c.specialties) DropdownMenuItem<String?>(value: s.id, child: Text(s.name))],
                    onChanged: (v) => c.specialtyId.value = v,
                  ),
                  const SizedBox(height: 16),
                  BusyButton(label: 'Add staff member', busy: c.busy.value, onPressed: c.save),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}

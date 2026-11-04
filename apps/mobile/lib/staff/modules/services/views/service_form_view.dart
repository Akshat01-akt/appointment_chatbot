import 'package:flutter/material.dart';
import 'package:get/get.dart';

import '../../../../app/core/theme.dart';
import '../../../../app/widgets/cards.dart';
import '../../../widgets/forms.dart';
import '../controllers/service_form_controller.dart';

class ServiceFormView extends GetView<ServiceFormController> {
  const ServiceFormView({super.key});

  @override
  Widget build(BuildContext context) {
    final t = context.t;
    final c = controller;
    Widget number(String key, String label, TextEditingController ctrl, String field, {bool decimal = false}) => Padding(
          padding: const EdgeInsets.only(bottom: 14),
          child: FormInput(key: Key(key), label: label, controller: ctrl, keyboard: TextInputType.numberWithOptions(decimal: decimal), error: c.fieldError(field), enabled: !c.busy.value),
        );
    return Scaffold(
      appBar: AppBar(backgroundColor: t.surface.withValues(alpha: 0.7), scrolledUnderElevation: 0, title: Text(c.editing ? 'Edit ${c.service!.name}' : 'Add a service', style: const TextStyle(fontWeight: FontWeight.w800))),
      body: Obx(
        () => ListView(
          padding: EdgeInsets.fromLTRB(16, 16, 16, 16 + MediaQuery.paddingOf(context).bottom), // clear of the phone's navigation bar
          children: [
            GlassCard(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  FormNotice(c.error.value),
                  Padding(padding: const EdgeInsets.only(bottom: 14), child: FormInput(key: const Key('name'), label: 'Name', controller: c.name, error: c.fieldError('name'), enabled: !c.busy.value)),
                  number('duration', 'Duration (minutes)', c.duration, 'duration'),
                  number('price', 'Price', c.price, 'price', decimal: true),
                  number('before', 'Buffer before (minutes)', c.bufferBefore, 'before'),
                  number('after', 'Buffer after (minutes)', c.bufferAfter, 'after'),
                  number('lead', 'Minimum notice (minutes)', c.lead, 'lead'),
                  number('cancel', 'Customer can change up to (hours before)', c.cancelWindow, 'cancel'),
                  BusyButton(label: c.editing ? 'Save changes' : 'Add service', busy: c.busy.value, onPressed: c.save),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}

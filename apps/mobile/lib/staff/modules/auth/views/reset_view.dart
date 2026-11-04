import 'package:flutter/material.dart';
import 'package:get/get.dart';

import '../../../widgets/forms.dart';
import '../controllers/reset_controller.dart';

class ResetView extends GetView<ResetController> {
  const ResetView({super.key});

  @override
  Widget build(BuildContext context) {
    return AuthFrame(
      title: 'Choose a new password',
      subtitle: 'Enter the code we emailed you and a new password.',
      child: Obx(() {
        final busy = controller.busy.value;
        return Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            FormNotice(controller.error.value),
            FormInput(key: const Key('email'), label: 'Email', controller: controller.email, keyboard: TextInputType.emailAddress, error: controller.fieldError('email'), enabled: !busy, textInputAction: TextInputAction.next),
            const SizedBox(height: 14),
            FormInput(key: const Key('code'), label: '6-digit code', controller: controller.code, keyboard: TextInputType.number, maxLength: 6, error: controller.fieldError('code'), enabled: !busy, textInputAction: TextInputAction.next),
            const SizedBox(height: 14),
            FormInput(key: const Key('password'), label: 'New password (12 or more characters)', controller: controller.password, obscure: true, error: controller.fieldError('password'), enabled: !busy, onSubmitted: (_) => controller.submit()),
            const SizedBox(height: 16),
            BusyButton(label: 'Change password', busy: busy, onPressed: controller.submit),
          ],
        );
      }),
    );
  }
}

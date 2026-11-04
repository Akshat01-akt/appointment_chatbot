import 'package:flutter/material.dart';
import 'package:get/get.dart';

import '../../../widgets/forms.dart';
import '../controllers/verify_controller.dart';

class VerifyView extends GetView<VerifyController> {
  const VerifyView({super.key});

  @override
  Widget build(BuildContext context) {
    return AuthFrame(
      title: 'Verify your email',
      subtitle: 'We sent a 6-digit code to ${controller.email}.',
      footer: TextButton(onPressed: () => Get.back<void>(), child: const Text('Not now')),
      child: Obx(
        () => Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            FormNotice(controller.notice.value, error: false),
            FormNotice(controller.error.value),
            FormInput(key: const Key('code'), label: '6-digit code', controller: controller.code, keyboard: TextInputType.number, maxLength: 6, error: controller.fieldError('code'), enabled: !controller.busy.value, autofocus: true, onSubmitted: (_) => controller.submit()),
            const SizedBox(height: 16),
            BusyButton(label: 'Verify', busy: controller.busy.value, onPressed: controller.submit),
            const SizedBox(height: 8),
            TextButton(onPressed: controller.busy.value ? null : controller.resend, child: const Text('Send a new code')),
          ],
        ),
      ),
    );
  }
}

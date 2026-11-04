import 'package:flutter/material.dart';
import 'package:get/get.dart';

import '../../../widgets/forms.dart';
import '../controllers/forgot_controller.dart';

class ForgotView extends GetView<ForgotController> {
  const ForgotView({super.key});

  @override
  Widget build(BuildContext context) {
    return AuthFrame(
      title: 'Reset your password',
      subtitle: "Enter your email and we'll send you a 6-digit code.",
      footer: TextButton(onPressed: () => Get.back<void>(), child: const Text('Back to log in')),
      child: Obx(
        () => Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            FormNotice(controller.error.value),
            FormInput(key: const Key('email'), label: 'Email', controller: controller.email, keyboard: TextInputType.emailAddress, error: controller.fieldError('email'), enabled: !controller.busy.value, autofocus: true, onSubmitted: (_) => controller.submit()),
            const SizedBox(height: 16),
            BusyButton(label: 'Send code', busy: controller.busy.value, onPressed: controller.submit),
          ],
        ),
      ),
    );
  }
}

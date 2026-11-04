import 'package:flutter/material.dart';
import 'package:get/get.dart';

import '../../../widgets/forms.dart';
import '../controllers/register_controller.dart';

class RegisterView extends GetView<RegisterController> {
  const RegisterView({super.key});

  @override
  Widget build(BuildContext context) {
    return AuthFrame(
      title: 'Create your clinic',
      subtitle: 'Start with your business details. You can change everything later.',
      footer: Row(
        mainAxisAlignment: MainAxisAlignment.center,
        children: [const Text('Already have an account?'), TextButton(onPressed: () => Get.back<void>(), child: const Text('Log in'))],
      ),
      child: Obx(() {
        final busy = controller.busy.value;
        return Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            FormNotice(controller.error.value),
            SwitchListTile(
              key: const Key('invited'),
              contentPadding: EdgeInsets.zero,
              title: const Text('I was invited to a clinic'),
              subtitle: const Text("You'll join their clinic instead of creating one."),
              value: controller.invited.value,
              onChanged: busy ? null : (v) => controller.invited.value = v,
            ),
            if (!controller.invited.value) ...[
              FormInput(key: const Key('clinic'), label: 'Clinic or business name', controller: controller.clinicName, error: controller.fieldError('clinic'), enabled: !busy, textInputAction: TextInputAction.next),
              const SizedBox(height: 14),
            ],
            FormInput(key: const Key('name'), label: 'Your name', controller: controller.fullName, error: controller.fieldError('name'), enabled: !busy, textInputAction: TextInputAction.next),
            const SizedBox(height: 14),
            FormInput(key: const Key('email'), label: 'Work email', controller: controller.email, keyboard: TextInputType.emailAddress, error: controller.fieldError('email'), enabled: !busy, textInputAction: TextInputAction.next),
            const SizedBox(height: 14),
            FormInput(key: const Key('password'), label: 'Password (12 or more characters)', controller: controller.password, obscure: true, error: controller.fieldError('password'), enabled: !busy, textInputAction: TextInputAction.next),
            const SizedBox(height: 14),
            FormInput(key: const Key('timezone'), label: 'Time zone', controller: controller.timezone, error: controller.fieldError('timezone'), enabled: !busy, onSubmitted: (_) => controller.submit()),
            const SizedBox(height: 16),
            BusyButton(label: 'Create account', busy: busy, onPressed: controller.submit),
          ],
        );
      }),
    );
  }
}

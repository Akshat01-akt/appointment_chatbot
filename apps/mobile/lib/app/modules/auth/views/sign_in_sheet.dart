import 'package:flutter/material.dart';
import 'package:get/get.dart';

import '../../../core/theme.dart';
import '../../../widgets/cards.dart';
import '../controllers/sign_in_controller.dart';

/// Opens the sign-in sheet. Resolves to true once the patient is signed in.
Future<bool> showSignIn() async {
  Get.delete<SignInController>(force: true);
  Get.put(SignInController());
  final signedIn = await Get.bottomSheet<bool>(
    const _SignInSheet(),
    isScrollControlled: true,
    backgroundColor: Colors.transparent,
  );
  Get.delete<SignInController>(force: true);
  return signedIn ?? false;
}

class _SignInSheet extends GetView<SignInController> {
  const _SignInSheet();

  @override
  Widget build(BuildContext context) {
    final t = context.t;
    return SheetFrame(
      child: SingleChildScrollView(
        child: Obx(
          () => Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Text(
                controller.sent.value
                    ? 'Enter your code'
                    : 'Sign in with your email',
                style: Theme.of(
                  context,
                ).textTheme.titleLarge?.copyWith(fontWeight: FontWeight.w800),
              ),
              const SizedBox(height: 6),
              Text(
                controller.sent.value
                    ? 'We sent a 6-digit code to ${controller.email.text.trim()}.'
                    : "We'll email you a 6-digit code. No password needed.",
                style: TextStyle(color: t.slate),
              ),
              const SizedBox(height: 16),
              AnimatedSwitcher(
                duration: const Duration(milliseconds: 250),
                child: controller.sent.value
                    ? TextField(
                        key: const Key('code-field'),
                        controller: controller.code,
                        enabled: !controller.busy.value,
                        autofocus: true,
                        keyboardType: TextInputType.number,
                        maxLength: 6,
                        decoration: const InputDecoration(
                          labelText: '6-digit code',
                          counterText: '',
                        ),
                        onSubmitted: (_) => controller.verify(),
                      )
                    : TextField(
                        key: const Key('email-field'),
                        controller: controller.email,
                        enabled: !controller.busy.value,
                        autofocus: true,
                        keyboardType: TextInputType.emailAddress,
                        autocorrect: false,
                        decoration: const InputDecoration(labelText: 'Email'),
                        onSubmitted: (_) => controller.sendCode(),
                      ),
              ),
              if (controller.error.value != null)
                Padding(
                  padding: const EdgeInsets.only(top: 10),
                  child: Text(
                    controller.error.value!,
                    style: TextStyle(color: t.danger),
                  ),
                ),
              const SizedBox(height: 16),
              FilledButton(
                onPressed: controller.busy.value
                    ? null
                    : (controller.sent.value
                          ? controller.verify
                          : controller.sendCode),
                child: controller.busy.value
                    ? const SizedBox(
                        width: 20,
                        height: 20,
                        child: CircularProgressIndicator(strokeWidth: 2.5),
                      )
                    : Text(controller.sent.value ? 'Sign in' : 'Send code'),
              ),
              if (controller.sent.value)
                TextButton(
                  onPressed: controller.busy.value
                      ? null
                      : controller.useDifferentEmail,
                  child: const Text('Use a different email'),
                ),
            ],
          ),
        ),
      ),
    );
  }
}

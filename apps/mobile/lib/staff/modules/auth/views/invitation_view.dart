import 'package:flutter/material.dart';
import 'package:get/get.dart';

import '../../../widgets/forms.dart';
import '../controllers/invitation_controller.dart';

class InvitationView extends GetView<InvitationController> {
  const InvitationView({super.key});

  @override
  Widget build(BuildContext context) {
    return AuthFrame(
      title: 'Join your clinic',
      subtitle: "You aren't part of a clinic yet. Paste the invitation link from your email. You must be signed in with the email address that was invited.",
      footer: TextButton(onPressed: controller.signOut, child: const Text('Sign out')),
      child: Obx(
        () => Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            FormNotice(controller.error.value),
            FormInput(key: const Key('link'), label: 'Invitation link', controller: controller.link, error: controller.fieldError('link'), enabled: !controller.busy.value, keyboard: TextInputType.url, maxLines: 2, onSubmitted: (_) => controller.submit()),
            const SizedBox(height: 16),
            BusyButton(label: 'Join clinic', busy: controller.busy.value, onPressed: controller.submit),
          ],
        ),
      ),
    );
  }
}

import 'package:flutter/material.dart';
import 'package:get/get.dart';

import '../../../../app/core/theme.dart';
import '../../../../entry/entry.dart';
import '../../../routes/staff_routes.dart';
import '../../../widgets/forms.dart';
import '../controllers/login_controller.dart';

class LoginView extends GetView<LoginController> {
  const LoginView({super.key});

  @override
  Widget build(BuildContext context) {
    return AuthFrame(
      title: 'Log in',
      subtitle: 'Welcome back. Manage your clinic, calendar and conversations.',
      footer: Column(
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              const Text('New here?'),
              TextButton(onPressed: () => Get.toNamed<void>(StaffRoutes.register), child: const Text('Create an account')),
            ],
          ),
          TextButton(key: const Key('switch-side'), onPressed: () => Get.find<ModeService>().switchSide(), child: const Text("I'm a patient")),
        ],
      ),
      child: Obx(
        () => Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            FormNotice(controller.notice.value, error: false),
            FormNotice(controller.error.value),
            FormInput(
              key: const Key('email'),
              label: 'Email',
              controller: controller.email,
              keyboard: TextInputType.emailAddress,
              error: controller.fieldError('email'),
              enabled: !controller.busy.value,
              textInputAction: TextInputAction.next,
            ),
            const SizedBox(height: 14),
            FormInput(
              key: const Key('password'),
              label: 'Password',
              controller: controller.password,
              obscure: true,
              error: controller.fieldError('password'),
              enabled: !controller.busy.value,
              textInputAction: TextInputAction.done,
              onSubmitted: (_) => controller.submit(),
            ),
            Theme(
              data: Theme.of(context).copyWith(dividerColor: Colors.transparent),
              child: ExpansionTile(
                key: const Key('server-tile'),
                initiallyExpanded: !controller.server.configured.value,
                tilePadding: EdgeInsets.zero,
                childrenPadding: const EdgeInsets.only(bottom: 8),
                title: Text('Server address', style: TextStyle(color: context.t.slate, fontSize: 14)),
                subtitle: Text(controller.server.origin.value, style: TextStyle(color: context.t.slate, fontSize: 12)),
                children: [
                  FormInput(
                    key: const Key('server'),
                    label: 'Server address',
                    hint: 'http://192.168.1.20:3000',
                    controller: controller.serverField,
                    keyboard: TextInputType.url,
                    error: controller.fieldError('server'),
                    enabled: !controller.busy.value,
                  ),
                ],
              ),
            ),
            const SizedBox(height: 8),
            BusyButton(label: 'Log in', busy: controller.busy.value, onPressed: controller.submit),
            Align(
              alignment: Alignment.centerLeft,
              child: TextButton(onPressed: () => Get.toNamed<void>(StaffRoutes.forgotPassword), child: const Text('Forgot your password?')),
            ),
          ],
        ),
      ),
    );
  }
}

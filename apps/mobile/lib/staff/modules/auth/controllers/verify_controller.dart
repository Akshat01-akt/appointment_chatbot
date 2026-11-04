import 'package:flutter/material.dart';
import 'package:get/get.dart';

import '../../../core/validators.dart';
import '../../../data/providers/staff_api.dart';
import '../../../routes/guards.dart';
import '../../../services/auth_service.dart';
import '../../../widgets/forms.dart';

/// Confirms the signed-in person's email with the 6-digit code we sent.
class VerifyController extends GetxController with FormBusy {
  final code = TextEditingController();
  final notice = RxnString();

  final _api = Get.find<StaffApi>();
  final _auth = Get.find<AuthService>();

  String get email => _auth.user?.email ?? '';

  @override
  void onInit() {
    super.onInit();
    clearOnEdit({'code': code});
  }

  @override
  void onClose() {
    code.dispose();
    super.onClose();
  }

  Future<void> submit() async {
    fieldErrors.clear();
    final problem = validateCode(code.text);
    if (problem != null) {
      fieldErrors['code'] = problem;
      return;
    }
    final ok = await run(() async {
      await _api.verifyEmail(email, code.text.trim());
      await _auth.refresh();
    });
    if (ok) Get.offAllNamed<void>(routeFor(_auth));
  }

  Future<void> resend() async {
    notice.value = null;
    final ok = await run(_api.resendVerification);
    if (ok) notice.value = 'We sent a new code to $email.';
  }
}

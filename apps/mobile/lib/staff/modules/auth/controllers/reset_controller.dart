import 'package:flutter/material.dart';
import 'package:get/get.dart';

import '../../../core/validators.dart';
import '../../../data/providers/staff_api.dart';
import '../../../routes/staff_routes.dart';
import '../../../widgets/forms.dart';

/// Step two: the code from the email plus a new password.
class ResetController extends GetxController with FormBusy {
  final email = TextEditingController();
  final code = TextEditingController();
  final password = TextEditingController();

  final _api = Get.find<StaffApi>();

  @override
  void onInit() {
    super.onInit();
    clearOnEdit({'email': email, 'code': code, 'password': password});
    final args = Get.arguments;
    if (args is Map && args['email'] is String) email.text = args['email'] as String;
  }

  @override
  void onClose() {
    for (final c in [email, code, password]) {
      c.dispose();
    }
    super.onClose();
  }

  Future<void> submit() async {
    fieldErrors.clear();
    void check(String field, String? problem) {
      if (problem != null) fieldErrors[field] = problem;
    }

    check('email', validateEmail(email.text));
    check('code', validateCode(code.text));
    check('password', validatePassword(password.text));
    if (fieldErrors.isNotEmpty) return;
    final ok = await run(() => _api.resetPassword(email.text.trim(), code.text.trim(), password.text));
    if (ok) {
      Get.offAllNamed<void>(StaffRoutes.login, arguments: {'notice': 'Password changed. Log in with your new password.', 'email': email.text.trim()});
    }
  }
}

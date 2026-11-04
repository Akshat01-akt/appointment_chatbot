import 'package:flutter/material.dart';
import 'package:get/get.dart';

import '../../../core/validators.dart';
import '../../../data/providers/staff_api.dart';
import '../../../routes/staff_routes.dart';
import '../../../widgets/forms.dart';

/// Step one of a password reset: ask for the code by email.
class ForgotController extends GetxController with FormBusy {
  final email = TextEditingController();

  final _api = Get.find<StaffApi>();

  @override
  void onInit() {
    super.onInit();
    clearOnEdit({'email': email});
  }

  @override
  void onClose() {
    email.dispose();
    super.onClose();
  }

  Future<void> submit() async {
    fieldErrors.clear();
    final problem = validateEmail(email.text);
    if (problem != null) {
      fieldErrors['email'] = problem;
      return;
    }
    final ok = await run(() => _api.forgotPassword(email.text.trim()));
    if (ok) await Get.toNamed<void>(StaffRoutes.resetPassword, arguments: {'email': email.text.trim()});
  }
}

import 'package:flutter/material.dart';
import 'package:get/get.dart';

import '../../../core/api.dart';
import '../../../services/clinic_service.dart';
import '../../../services/session_service.dart';

/// Email-code sign-in: ask for a 6-digit code by email, then verify it.
class SignInController extends GetxController {
  final email = TextEditingController();
  final code = TextEditingController();
  final sent = false.obs;
  final busy = false.obs;
  final error = RxnString();

  final _clinic = Get.find<ClinicService>();
  final _session = Get.find<SessionService>();

  @override
  void onClose() {
    email.dispose();
    code.dispose();
    super.onClose();
  }

  Future<void> sendCode() async {
    final address = email.text.trim();
    if (!address.contains('@')) {
      error.value = 'Enter a valid email address.';
      return;
    }
    await _run(() async {
      await _clinic.api.requestCode(address);
      sent.value = true;
    });
  }

  Future<void> verify() async {
    await _run(() async {
      await _clinic.api.verifyCode(email.text.trim(), code.text.trim());
      await _session.refresh();
      _session.visitsChanged.value++;
      Get.back<bool>(result: true);
    });
  }

  void useDifferentEmail() {
    sent.value = false;
    code.clear();
    error.value = null;
  }

  Future<void> _run(Future<void> Function() action) async {
    busy.value = true;
    error.value = null;
    try {
      await action();
    } on ApiError catch (e) {
      error.value = e.message;
    } finally {
      busy.value = false;
    }
  }
}

import 'package:flutter/material.dart';
import 'package:get/get.dart';

import '../../../core/validators.dart';
import '../../../routes/guards.dart';
import '../../../services/auth_service.dart';
import '../../../widgets/forms.dart';

/// Creates an account. Either a new clinic is created with it, or (for someone invited to an existing clinic)
/// the account is made without one and the invitation is accepted next.
class RegisterController extends GetxController with FormBusy {
  final clinicName = TextEditingController();
  final fullName = TextEditingController();
  final email = TextEditingController();
  final password = TextEditingController();
  final timezone = TextEditingController(text: 'Asia/Kolkata');
  final invited = false.obs;

  final _auth = Get.find<AuthService>();

  @override
  void onInit() {
    super.onInit();
    clearOnEdit({'clinic': clinicName, 'name': fullName, 'email': email, 'password': password, 'timezone': timezone});
  }

  @override
  void onClose() {
    for (final c in [clinicName, fullName, email, password, timezone]) {
      c.dispose();
    }
    super.onClose();
  }

  Future<void> submit() async {
    fieldErrors.clear();
    void check(String field, String? problem) {
      if (problem != null) fieldErrors[field] = problem;
    }

    if (!invited.value) check('clinic', clinicName.text.trim().length < 2 ? 'Enter your clinic or business name.' : null);
    check('name', validateRequired(fullName.text, 'Enter your name.'));
    check('email', validateEmail(email.text));
    check('password', validatePassword(password.text));
    check('timezone', isKnownTimeZone(timezone.text.trim()) ? null : 'Use a time zone like Asia/Kolkata.');
    if (fieldErrors.isNotEmpty) return;

    final ok = await run(() => _auth.register(
          email: email.text.trim(),
          password: password.text,
          fullName: fullName.text.trim(),
          organizationName: invited.value ? null : clinicName.text.trim(),
          timezone: timezone.text.trim(),
        ));
    if (ok) Get.offAllNamed<void>(routeFor(_auth));
  }
}

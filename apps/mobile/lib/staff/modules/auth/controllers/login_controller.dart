import 'package:flutter/material.dart';
import 'package:get/get.dart';

import '../../../../app/core/server.dart';
import '../../../../app/services/server_service.dart';
import '../../../core/validators.dart';
import '../../../routes/guards.dart';
import '../../../services/auth_service.dart';
import '../../../widgets/forms.dart';

class LoginController extends GetxController with FormBusy {
  final email = TextEditingController();
  final password = TextEditingController();
  final serverField = TextEditingController();
  final server = Get.find<ServerService>();
  final notice = RxnString(); // for example "Password changed. Log in."

  final _auth = Get.find<AuthService>();

  @override
  void onInit() {
    super.onInit();
    clearOnEdit({'email': email, 'password': password, 'server': serverField});
    serverField.text = server.origin.value;
    final args = Get.arguments;
    if (args is Map && args['notice'] is String) notice.value = args['notice'] as String;
    if (args is Map && args['email'] is String) email.text = args['email'] as String;
  }

  @override
  void onClose() {
    email.dispose();
    password.dispose();
    serverField.dispose();
    super.onClose();
  }

  Future<void> submit() async {
    fieldErrors.clear();
    final e = validateEmail(email.text);
    if (e != null) fieldErrors['email'] = e;
    if (password.text.isEmpty) fieldErrors['password'] = 'Enter your password.';
    final wanted = normalizeServer(serverField.text);
    if (wanted == null) fieldErrors['server'] = 'Enter the server address like http://192.168.1.20:3000.';
    if (fieldErrors.isNotEmpty) return;
    notice.value = null;
    final previous = server.origin.value;
    final ok = await run(() async {
      if (wanted != null && wanted != previous) await server.set(wanted);
      await _auth.signIn(email.text.trim(), password.text);
    });
    if (!ok && wanted != previous && error.value != null && error.value!.contains(wanted ?? '')) {
      // The new address did not work: go back to the one that did, so the app is not left pointing nowhere.
      await server.set(previous);
      serverField.text = previous;
    }
    if (ok) Get.offAllNamed<void>(routeFor(_auth));
  }
}

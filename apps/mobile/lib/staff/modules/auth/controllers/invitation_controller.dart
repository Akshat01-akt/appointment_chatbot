import 'package:flutter/material.dart';
import 'package:get/get.dart';

import '../../../core/validators.dart';
import '../../../routes/guards.dart';
import '../../../routes/staff_routes.dart';
import '../../../services/auth_service.dart';
import '../../../widgets/forms.dart';

/// Joining an existing clinic: paste the invitation link (or just its code) from the email.
class InvitationController extends GetxController with FormBusy {
  final link = TextEditingController();

  final _auth = Get.find<AuthService>();

  @override
  void onInit() {
    super.onInit();
    clearOnEdit({'link': link});
  }

  @override
  void onClose() {
    link.dispose();
    super.onClose();
  }

  Future<void> submit() async {
    fieldErrors.clear();
    final token = parseInvitationToken(link.text);
    if (token == null) {
      fieldErrors['link'] = 'Paste the invitation link from your email.';
      return;
    }
    final ok = await run(() async {
      await _auth.api.acceptInvitation(token);
      await _auth.refresh();
    });
    if (ok) Get.offAllNamed<void>(routeFor(_auth));
  }

  Future<void> signOut() async {
    await _auth.signOut();
    Get.offAllNamed<void>(StaffRoutes.login);
  }
}

import 'package:flutter/material.dart';
import 'package:get/get.dart';

import '../../../data/models/clinic_models.dart';
import '../../../data/providers/clinic_repository.dart';
import '../../../widgets/forms.dart';
import 'staff_controller.dart';

/// Adding a staff member (a doctor patients can book).
class StaffFormController extends GetxController with FormBusy {
  final name = TextEditingController();
  final title = TextEditingController();
  final specialtyId = RxnString();
  final specialties = <Specialty>[].obs;

  final _repo = Get.find<ClinicRepository>();

  @override
  void onInit() {
    super.onInit();
    clearOnEdit({'name': name});
    _repo.specialties().then(specialties.assignAll).catchError((Object _) {
      // The specialty is optional; the form works without the list.
    });
  }

  @override
  void onClose() {
    name.dispose();
    title.dispose();
    super.onClose();
  }

  Future<void> save() async {
    fieldErrors.clear();
    if (name.text.trim().isEmpty) {
      fieldErrors['name'] = 'Enter a name.';
      return;
    }
    final ok = await run(() => _repo.createStaff(name: name.text.trim(), title: title.text.trim().isEmpty ? null : title.text.trim(), specialtyId: specialtyId.value));
    if (ok) {
      if (Get.isRegistered<StaffController>()) await Get.find<StaffController>().load();
      Get.back<void>();
    }
  }
}

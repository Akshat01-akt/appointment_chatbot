import 'package:flutter/material.dart';
import 'package:get/get.dart';

import '../../../../app/core/api.dart';
import '../../../core/permissions.dart';
import '../../../data/models/clinic_models.dart';
import '../../../data/providers/clinic_repository.dart';
import '../../../services/auth_service.dart';

/// What patients can book: the list, and for owners and admins, activate/deactivate and delete.
class ServicesController extends GetxController {
  final items = <Service>[].obs;
  final loading = true.obs;
  final error = RxnString();

  final _repo = Get.find<ClinicRepository>();
  final _auth = Get.find<AuthService>();

  bool get canEdit => _auth.can(Area.services);

  @override
  void onInit() {
    super.onInit();
    load();
  }

  Future<void> load() async {
    loading.value = true;
    error.value = null;
    try {
      items.assignAll(await _repo.services());
    } on ApiError catch (e) {
      error.value = e.message;
    } finally {
      loading.value = false;
    }
  }

  Future<void> toggle(Service s) => _act(() => _repo.updateService(s.id, {'is_active': !s.isActive}));

  Future<void> remove(Service s) async {
    final sure = await Get.dialog<bool>(
      AlertDialog(
        title: Text('Delete ${s.name}?'),
        content: const Text('Patients will no longer be able to book it. Past appointments are kept.'),
        actions: [
          TextButton(onPressed: () => Get.back<bool>(result: false), child: const Text('Keep it')),
          FilledButton(onPressed: () => Get.back<bool>(result: true), child: const Text('Delete')),
        ],
      ),
    );
    if (sure == true) await _act(() => _repo.deleteService(s.id));
  }

  Future<void> _act(Future<void> Function() action) async {
    error.value = null;
    try {
      await action();
      await load();
    } on ApiError catch (e) {
      error.value = e.message;
    }
  }
}

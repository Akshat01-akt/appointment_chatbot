import 'package:get/get.dart';

import '../../../../app/core/api.dart';
import '../../../data/models/notification_model.dart';
import '../../../data/providers/clinic_repository.dart';
import '../../shell/controllers/shell_controller.dart';

/// The bell list: what happened in the clinic, newest first. Unread ones are marked as they are opened.
class NotificationsController extends GetxController {
  final items = <StaffNotification>[].obs;
  final loading = true.obs;
  final error = RxnString();

  final _repo = Get.find<ClinicRepository>();

  @override
  void onInit() {
    super.onInit();
    load();
  }

  Future<void> load() async {
    loading.value = true;
    error.value = null;
    try {
      items.assignAll(await _repo.notifications());
    } on ApiError catch (e) {
      error.value = e.message;
    } finally {
      loading.value = false;
    }
    _refreshBadge();
  }

  Future<void> open(StaffNotification n) async {
    if (n.read) return;
    try {
      await _repo.markNotificationRead(n.id);
      final i = items.indexWhere((x) => x.id == n.id);
      if (i >= 0) items[i] = StaffNotification(id: n.id, kind: n.kind, title: n.title, body: n.body, link: n.link, createdAt: n.createdAt, read: true);
      _refreshBadge();
    } on ApiError catch (e) {
      error.value = e.message;
    }
  }

  Future<void> readAll() async {
    try {
      await _repo.markAllNotificationsRead();
      await load();
    } on ApiError catch (e) {
      error.value = e.message;
    }
  }

  int get unread => items.where((n) => !n.read).length;

  void _refreshBadge() {
    if (Get.isRegistered<ShellController>()) Get.find<ShellController>().refreshUnread();
  }
}

import 'dart:async';

import 'package:flutter/material.dart';
import 'package:get/get.dart';

import '../../../../app/services/push_service.dart';
import '../../../../app/services/theme_service.dart';
import '../../../core/permissions.dart';
import '../../../data/models/auth_models.dart';
import '../../../data/providers/clinic_repository.dart';
import '../../../routes/staff_routes.dart';
import '../../../services/auth_service.dart';

enum ShellTab {
  overview('Overview', Icons.dashboard_outlined, Icons.dashboard_rounded),
  calendar('Calendar', Icons.event_outlined, Icons.event_rounded),
  inbox('Inbox', Icons.forum_outlined, Icons.forum_rounded),
  more('More', Icons.apps_outlined, Icons.apps_rounded);

  const ShellTab(this.label, this.icon, this.selectedIcon);

  final String label;
  final IconData icon;
  final IconData selectedIcon;
}

/// The tabs a role gets: Inbox needs permission to read conversations (doctors do not have it).
List<ShellTab> tabsFor(Role? role) => [
      ShellTab.overview,
      ShellTab.calendar,
      if (hasPermission(role, Permission.conversationsRead)) ShellTab.inbox,
      ShellTab.more,
    ];

/// The frame around the main tabs: which tab, the "waiting for you" badge, and the account menu actions.
class ShellController extends GetxController {
  final tab = 0.obs;
  final waiting = 0.obs;
  final unread = 0.obs; // unread items in the notification bell

  final auth = Get.find<AuthService>();
  final _repo = Get.find<ClinicRepository>();
  Timer? _poll;
  Worker? _push;

  @override
  void onInit() {
    super.onInit();
    refreshWaiting();
    refreshUnread();
    _poll = Timer.periodic(const Duration(seconds: 20), (_) {
      refreshWaiting();
      refreshUnread();
    });
    // A push that arrives while the app is open updates the counts straight away.
    if (Get.isRegistered<PushService>()) {
      _push = ever(Get.find<PushService>().latest, (_) {
        refreshWaiting();
        refreshUnread();
      });
    }
  }

  @override
  void onClose() {
    _poll?.cancel();
    _push?.dispose();
    super.onClose();
  }

  Future<void> refreshUnread() async {
    try {
      unread.value = await _repo.unreadNotifications();
    } catch (_) {
      // Not fatal; the badge simply does not update.
    }
  }

  /// Chats waiting for a person. Quietly stays 0 if the role cannot read conversations.
  Future<void> refreshWaiting() async {
    try {
      waiting.value = await _repo.needsAttention();
    } catch (_) {
      // Not fatal; the badge simply does not update.
    }
  }

  List<ShellTab> get tabs => tabsFor(auth.role);

  ShellTab get current => tabs[tab.value.clamp(0, tabs.length - 1)];

  void select(int index) {
    tab.value = index;
    if (tabs[index] == ShellTab.inbox) refreshWaiting();
  }

  String get clinicName => auth.active.value?.organizationName ?? '';
  String get roleLabel => auth.role?.label ?? '';
  bool get showVerifyBanner => auth.signedIn && !auth.emailVerified;

  void toggleTheme() => Get.find<ThemeService>().toggle();

  Future<void> switchClinic() async {
    await Get.toNamed<void>(StaffRoutes.chooseClinic);
  }

  bool get hasSeveralClinics => auth.memberships.length > 1;

  Future<void> signOut() async {
    await auth.signOut();
    Get.offAllNamed<void>(StaffRoutes.login);
  }

  Membership? get active => auth.active.value;
}

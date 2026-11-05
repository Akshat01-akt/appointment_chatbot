import 'package:flutter/material.dart';
import 'package:get/get.dart';

import '../../../../app/core/theme.dart';
import '../../../core/permissions.dart';
import '../../../routes/staff_routes.dart';
import '../../calendar/views/calendar_view.dart';
import '../../inbox/views/inbox_view.dart';
import '../../more/views/more_view.dart';
import '../../overview/views/overview_view.dart';
import '../controllers/shell_controller.dart';

class ShellView extends GetView<ShellController> {
  const ShellView({super.key});

  @override
  Widget build(BuildContext context) {
    final t = context.t;
    return Obx(() {
      final tabs = controller.tabs;
      final current = controller.current;
      return Scaffold(
        appBar: AppBar(
          backgroundColor: t.surface.withValues(alpha: 0.7),
          scrolledUnderElevation: 0,
          titleSpacing: 16,
          title: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(controller.clinicName, style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 17)),
              Text(controller.roleLabel, style: TextStyle(color: t.slate, fontSize: 12)),
            ],
          ),
          actions: [
            Obx(
              () => IconButton(
                key: const Key('bell'),
                tooltip: controller.unread.value > 0 ? 'Notifications, ${controller.unread.value} unread' : 'Notifications',
                onPressed: () => Get.toNamed<void>(StaffRoutes.notifications),
                icon: Badge(isLabelVisible: controller.unread.value > 0, label: Text('${controller.unread.value}'), child: const Icon(Icons.notifications_outlined)),
              ),
            ),
            IconButton(
              tooltip: 'Switch theme',
              onPressed: controller.toggleTheme,
              icon: AnimatedSwitcher(
                duration: const Duration(milliseconds: 350),
                transitionBuilder: (child, anim) => RotationTransition(turns: Tween(begin: 0.75, end: 1.0).animate(anim), child: FadeTransition(opacity: anim, child: child)),
                child: Icon(Theme.of(context).brightness == Brightness.dark ? Icons.dark_mode_rounded : Icons.light_mode_rounded, key: ValueKey(Theme.of(context).brightness)),
              ),
            ),
            PopupMenuButton<String>(
              key: const Key('account-menu'),
              tooltip: 'Account',
              onSelected: (v) {
                switch (v) {
                  case 'switch':
                    controller.switchClinic();
                  case 'verify':
                    Get.toNamed<void>(StaffRoutes.verifyEmail);
                  case 'out':
                    controller.signOut();
                }
              },
              itemBuilder: (_) => [
                PopupMenuItem(enabled: false, child: Text(controller.auth.user?.email ?? '')),
                if (controller.showVerifyBanner) const PopupMenuItem(value: 'verify', child: Text('Verify your email')),
                if (controller.hasSeveralClinics) const PopupMenuItem(value: 'switch', child: Text('Switch clinic')),
                const PopupMenuItem(value: 'out', child: Text('Sign out')),
              ],
            ),
          ],
        ),
        floatingActionButton: current == ShellTab.calendar && controller.auth.can(Area.appointments)
            ? FloatingActionButton.extended(key: const Key('new-appointment'), onPressed: () => Get.toNamed<void>(StaffRoutes.newAppointment), icon: const Icon(Icons.add_rounded), label: const Text('New appointment'))
            : null,
        body: Column(
          children: [
            if (controller.showVerifyBanner)
              Material(
                color: t.holdSoft,
                child: InkWell(
                  onTap: () => Get.toNamed<void>(StaffRoutes.verifyEmail),
                  child: Padding(
                    padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
                    child: Row(children: [
                      Icon(Icons.mark_email_unread_rounded, color: t.hold, size: 18),
                      const SizedBox(width: 8),
                      Expanded(child: Text('Verify your email to keep your account secure.', style: TextStyle(color: t.hold, fontSize: 13))),
                      Text('Verify', style: TextStyle(color: t.hold, fontWeight: FontWeight.w800)),
                    ]),
                  ),
                ),
              ),
            Expanded(
              child: IndexedStack(
                index: controller.tab.value.clamp(0, tabs.length - 1),
                children: [
                  for (final tab in tabs)
                    switch (tab) {
                      ShellTab.overview => const OverviewView(),
                      ShellTab.calendar => const CalendarView(),
                      ShellTab.inbox => const InboxView(),
                      ShellTab.more => const MoreView(),
                    },
                ],
              ),
            ),
          ],
        ),
        bottomNavigationBar: NavigationBar(
          selectedIndex: controller.tab.value.clamp(0, tabs.length - 1),
          onDestinationSelected: controller.select,
          destinations: [
            for (final tab in tabs)
              NavigationDestination(
                icon: tab == ShellTab.inbox && controller.waiting.value > 0 ? Badge(label: Text('${controller.waiting.value}'), child: Icon(tab.icon)) : Icon(tab.icon),
                selectedIcon: tab == ShellTab.inbox && controller.waiting.value > 0 ? Badge(label: Text('${controller.waiting.value}'), child: Icon(tab.selectedIcon)) : Icon(tab.selectedIcon),
                label: tab.label,
              ),
          ],
        ),
      );
    });
  }
}

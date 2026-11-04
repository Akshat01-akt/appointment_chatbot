import 'package:flutter/material.dart';
import 'package:get/get.dart';

import '../../../core/theme.dart';
import '../../appointments/views/appointments_view.dart';
import '../../contact/views/contact_view.dart';
import '../../home/views/home_view.dart';
import '../controllers/shell_controller.dart';

class ShellView extends GetView<ShellController> {
  const ShellView({super.key});

  @override
  Widget build(BuildContext context) {
    final t = context.t;
    return Scaffold(
      appBar: AppBar(
        backgroundColor: t.surface.withValues(alpha: 0.7),
        scrolledUnderElevation: 0,
        title: Obx(() => Text(controller.clinicName, style: const TextStyle(fontWeight: FontWeight.w800))),
        actions: [
          IconButton(
            tooltip: 'Switch theme',
            onPressed: controller.toggleTheme,
            icon: AnimatedSwitcher(
              duration: const Duration(milliseconds: 350),
              transitionBuilder: (child, anim) => RotationTransition(turns: Tween(begin: 0.75, end: 1.0).animate(anim), child: FadeTransition(opacity: anim, child: child)),
              child: Icon(
                Theme.of(context).brightness == Brightness.dark ? Icons.dark_mode_rounded : Icons.light_mode_rounded,
                key: ValueKey(Theme.of(context).brightness),
              ),
            ),
          ),
          PopupMenuButton<String>(
            tooltip: 'More',
            onSelected: (v) {
              if (v == 'switch') controller.changeClinic();
            },
            itemBuilder: (_) => const [PopupMenuItem(value: 'switch', child: Text('Change clinic'))],
          ),
        ],
      ),
      body: Obx(() => IndexedStack(index: controller.tab.value, children: const [HomeView(), AppointmentsView(), ContactView()])),
      bottomNavigationBar: Obx(
        () => NavigationBar(
          selectedIndex: controller.tab.value,
          onDestinationSelected: controller.select,
          destinations: const [
            NavigationDestination(icon: Icon(Icons.chat_bubble_outline_rounded), selectedIcon: Icon(Icons.chat_bubble_rounded), label: 'Book a visit'),
            NavigationDestination(icon: Icon(Icons.event_outlined), selectedIcon: Icon(Icons.event_rounded), label: 'My appointments'),
            NavigationDestination(icon: Icon(Icons.call_outlined), selectedIcon: Icon(Icons.call_rounded), label: 'Contact'),
          ],
        ),
      ),
    );
  }
}

import 'package:flutter/material.dart';
import 'package:get/get.dart';
import 'package:intl/intl.dart';

import '../../../../app/core/theme.dart';
import '../../../../app/widgets/cards.dart';
import '../../../widgets/forms.dart';
import '../controllers/notifications_controller.dart';

class NotificationsView extends GetView<NotificationsController> {
  const NotificationsView({super.key});

  @override
  Widget build(BuildContext context) {
    final t = context.t;
    final c = controller;
    return Scaffold(
      appBar: AppBar(
        backgroundColor: t.surface.withValues(alpha: 0.7),
        scrolledUnderElevation: 0,
        title: const Text('Notifications', style: TextStyle(fontWeight: FontWeight.w800)),
        actions: [
          Obx(() => c.unread == 0 ? const SizedBox.shrink() : TextButton(key: const Key('read-all'), onPressed: c.readAll, child: const Text('Mark all read'))),
        ],
      ),
      body: Obx(() {
        if (c.loading.value && c.items.isEmpty) return const Center(child: CircularProgressIndicator());
        return RefreshIndicator(
          onRefresh: c.load,
          child: ListView(
            physics: const AlwaysScrollableScrollPhysics(),
            padding: EdgeInsets.fromLTRB(16, 16, 16, 16 + MediaQuery.paddingOf(context).bottom),
            children: [
              FormNotice(c.error.value),
              if (c.items.isEmpty && c.error.value == null) Padding(padding: const EdgeInsets.all(24), child: Center(child: Text('Nothing yet. New and changed appointments and patient requests show up here.', textAlign: TextAlign.center, style: TextStyle(color: t.slate)))),
              for (final (i, n) in c.items.indexed)
                Reveal(
                  index: i.clamp(0, 6),
                  child: Padding(
                    padding: const EdgeInsets.only(bottom: 8),
                    child: GlassCard(
                      padding: EdgeInsets.zero,
                      child: ListTile(
                        key: Key('notification-${n.id}'),
                        onTap: () => c.open(n),
                        leading: Icon(n.read ? Icons.notifications_none_rounded : Icons.notifications_active_rounded, color: n.read ? t.slate : t.booked),
                        title: Text(n.title, style: TextStyle(fontWeight: n.read ? FontWeight.w500 : FontWeight.w800)),
                        subtitle: Text('${n.body}\n${DateFormat('d MMM, h:mm a').format(n.createdAt.toLocal())}', style: TextStyle(color: t.slate)),
                        isThreeLine: true,
                      ),
                    ),
                  ),
                ),
            ],
          ),
        );
      }),
    );
  }
}

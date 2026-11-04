import 'package:flutter/material.dart';
import 'package:get/get.dart';

import '../../../core/theme.dart';
import '../../../core/time.dart';
import '../../../widgets/cards.dart';
import '../controllers/contact_controller.dart';

class ContactView extends GetView<ContactController> {
  const ContactView({super.key});

  @override
  Widget build(BuildContext context) {
    final t = context.t;
    return SafeArea(
      bottom: false,
      child: Obx(() {
        final info = controller.info.value;
        if (controller.loading.value && info == null) return const Center(child: CircularProgressIndicator());
        if (info == null) {
          return Center(
            child: Padding(
              padding: const EdgeInsets.all(24),
              child: Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Text(controller.error.value ?? "Couldn't load the contact details.", textAlign: TextAlign.center, style: TextStyle(color: t.danger)),
                  const SizedBox(height: 12),
                  OutlinedButton(onPressed: controller.load, child: const Text('Try again')),
                ],
              ),
            ),
          );
        }
        final rows = <Widget>[
          if (info.phone != null) _Row(icon: Icons.call_rounded, label: 'Call', value: info.phone!, onTap: () => controller.call(info.phone!)),
          if (info.email != null) _Row(icon: Icons.mail_rounded, label: 'Email', value: info.email!, onTap: () => controller.email(info.email!)),
          if (info.address != null) _Row(icon: Icons.place_rounded, label: 'Address', value: info.address!),
        ];
        return RefreshIndicator(
          onRefresh: controller.load,
          child: ListView(
            physics: const AlwaysScrollableScrollPhysics(),
            padding: const EdgeInsets.all(16),
            children: [
              Reveal(child: Text(info.name, style: Theme.of(context).textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w800))),
              const SizedBox(height: 12),
              if (rows.isNotEmpty)
                Reveal(
                  index: 1,
                  child: TiltCard(maxDegrees: 3, child: GlassCard(padding: const EdgeInsets.symmetric(vertical: 6), child: Column(children: rows))),
                ),
              const SizedBox(height: 12),
              if (info.hours.isNotEmpty)
                Reveal(
                  index: 2,
                  child: TiltCard(
                    maxDegrees: 3,
                    child: GlassCard(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text('Opening hours', style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w800)),
                          const SizedBox(height: 8),
                          for (final h in info.hours)
                            Padding(
                              padding: const EdgeInsets.symmetric(vertical: 4),
                              child: Row(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  SizedBox(width: 56, child: Text(weekdayShort[h.weekday], style: TextStyle(color: t.slate))),
                                  Expanded(child: Text(h.spans.join(', '), style: const TextStyle(fontWeight: FontWeight.w600))),
                                ],
                              ),
                            ),
                        ],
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

class _Row extends StatelessWidget {
  const _Row({required this.icon, required this.label, required this.value, this.onTap});

  final IconData icon;
  final String label;
  final String value;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    final t = context.t;
    return ListTile(
      onTap: onTap,
      leading: CircleAvatar(backgroundColor: t.bookedSoft, child: Icon(icon, color: t.booked, size: 20)),
      title: Text(value, style: const TextStyle(fontWeight: FontWeight.w600)),
      subtitle: Text(label, style: TextStyle(color: t.slate)),
      trailing: onTap == null ? null : Icon(Icons.chevron_right_rounded, color: t.slate),
    );
  }
}

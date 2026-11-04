import 'package:flutter/material.dart';
import 'package:get/get.dart';

import '../../../../app/core/theme.dart';
import '../../../../app/core/time.dart';
import '../../../../app/widgets/cards.dart';
import '../controllers/overview_controller.dart';

class OverviewView extends GetView<OverviewController> {
  const OverviewView({super.key});

  @override
  Widget build(BuildContext context) {
    final t = context.t;
    return Obx(() {
      if (controller.loading.value && controller.upcoming.isEmpty && controller.today.value == 0) {
        return const Center(child: CircularProgressIndicator());
      }
      if (controller.error.value != null) {
        return Center(
          child: Padding(
            padding: const EdgeInsets.all(24),
            child: Column(mainAxisSize: MainAxisSize.min, children: [
              Text(controller.error.value!, textAlign: TextAlign.center, style: TextStyle(color: t.danger)),
              const SizedBox(height: 12),
              OutlinedButton(onPressed: controller.load, child: const Text('Try again')),
            ]),
          ),
        );
      }
      final stats = [
        ('Today', controller.today.value, 'appointments'),
        ('This week', controller.thisWeek.value, 'appointments'),
        ('Services', controller.activeServices.value, 'bookable'),
        ('Team', controller.activeStaff.value, 'active staff'),
      ];
      return RefreshIndicator(
        onRefresh: controller.load,
        child: ListView(
          physics: const AlwaysScrollableScrollPhysics(),
          padding: const EdgeInsets.all(16),
          children: [
            if (!controller.setupComplete) Reveal(child: _Setup(controller: controller)),
            LayoutBuilder(
              builder: (context, box) {
                final tileWidth = (box.maxWidth - 12) / 2;
                return Wrap(
                  spacing: 12,
                  runSpacing: 12,
                  children: [
                    for (final (i, s) in stats.indexed)
                      SizedBox(
                        width: tileWidth,
                        child: Reveal(
                          index: i,
                          child: TiltCard(
                            maxDegrees: 4,
                            child: GlassCard(
                              padding: const EdgeInsets.all(14),
                              child: SizedBox(
                                width: double.infinity,
                                child: Column(
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  mainAxisSize: MainAxisSize.min,
                                  children: [
                                    Text(s.$1, style: TextStyle(color: t.slate, fontSize: 13)),
                                    _Count(value: s.$2),
                                    Text(s.$3, style: TextStyle(color: t.slate, fontSize: 13)),
                                  ],
                                ),
                              ),
                            ),
                          ),
                        ),
                      ),
                  ],
                );
              },
            ),
            const SizedBox(height: 20),
            Text('Upcoming appointments', style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w800)),
            const SizedBox(height: 8),
            if (controller.upcoming.isEmpty)
              GlassCard(child: Text('Nothing booked yet. Add services, staff and their hours, then book the first appointment from the calendar.', style: TextStyle(color: t.slate)))
            else
              for (final (i, a) in controller.upcoming.indexed)
                Reveal(
                  index: i,
                  child: Padding(
                    padding: const EdgeInsets.only(bottom: 8),
                    child: GlassCard(
                      padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
                      radius: 16,
                      child: Row(
                        children: [
                          Expanded(
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Text(a.customerName, style: const TextStyle(fontWeight: FontWeight.w700)),
                                Text('${a.serviceName} with ${a.staffName}', style: TextStyle(color: t.slate, fontSize: 13)),
                              ],
                            ),
                          ),
                          Text(formatDateTime(a.startAt, controller.zone.value), style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w600)),
                        ],
                      ),
                    ),
                  ),
                ),
          ],
        ),
      );
    });
  }
}

/// A number that counts up to its value when it appears.
class _Count extends StatelessWidget {
  const _Count({required this.value});

  final int value;

  @override
  Widget build(BuildContext context) => TweenAnimationBuilder<double>(
        tween: Tween(begin: 0, end: value.toDouble()),
        duration: const Duration(milliseconds: 800),
        curve: Curves.easeOutCubic,
        builder: (context, v, _) => Text('${v.round()}', style: Theme.of(context).textTheme.displaySmall?.copyWith(fontWeight: FontWeight.w800)),
      );
}

class _Setup extends StatelessWidget {
  const _Setup({required this.controller});

  final OverviewController controller;

  @override
  Widget build(BuildContext context) {
    final t = context.t;
    final next = controller.setup.where((s) => !s.done).firstOrNull;
    return Padding(
      padding: const EdgeInsets.only(bottom: 16),
      child: GlassCard(
        highlight: true,
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Expanded(child: Text('Get ready for your first booking', style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w800))),
                Text('${controller.finished} of ${controller.setup.length}', style: TextStyle(color: t.slate)),
              ],
            ),
            const SizedBox(height: 10),
            ClipRRect(
              borderRadius: BorderRadius.circular(8),
              child: TweenAnimationBuilder<double>(
                tween: Tween(begin: 0, end: controller.finished / controller.setup.length),
                duration: const Duration(milliseconds: 700),
                curve: Curves.easeOutCubic,
                builder: (context, v, _) => LinearProgressIndicator(value: v, minHeight: 8, backgroundColor: t.line, color: t.booked),
              ),
            ),
            const SizedBox(height: 8),
            for (final s in controller.setup)
              ListTile(
                contentPadding: EdgeInsets.zero,
                dense: true,
                onTap: s.done ? null : () => Get.toNamed<void>(s.route),
                leading: Icon(s.done ? Icons.check_circle_rounded : Icons.radio_button_unchecked_rounded, color: s.done ? t.booked : t.slate),
                title: Text(s.title, style: TextStyle(fontWeight: FontWeight.w600, decoration: s.done ? TextDecoration.lineThrough : null, color: s.done ? t.slate : t.ink)),
                subtitle: s.done ? null : Text(s.hint),
                trailing: s == next ? Icon(Icons.arrow_forward_rounded, color: t.booked) : null,
              ),
          ],
        ),
      ),
    );
  }
}

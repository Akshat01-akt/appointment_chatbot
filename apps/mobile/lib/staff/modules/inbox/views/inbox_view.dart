import 'package:flutter/material.dart';
import 'package:get/get.dart';

import '../../../../app/core/scale.dart';
import '../../../../app/core/theme.dart';
import '../../../../app/widgets/cards.dart';
import '../../../data/models/workspace_models.dart';
import '../controllers/inbox_controller.dart';

class InboxView extends GetView<InboxController> {
  const InboxView({super.key});

  @override
  Widget build(BuildContext context) {
    final t = context.t;
    return Obx(
      () => Column(
        children: [
          SizedBox(
            height: textScaledHeight(context, 52),
            child: ListView(
              scrollDirection: Axis.horizontal,
              padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
              children: [
                for (final (status, label) in InboxController.filters)
                  Padding(
                    padding: const EdgeInsets.only(right: 8),
                    child: ChoiceChip(
                      key: Key('filter-$label'),
                      label: Text(label),
                      selected: controller.filter.value == status,
                      onSelected: (_) => controller.setFilter(status),
                    ),
                  ),
              ],
            ),
          ),
          if (controller.error.value != null) Padding(padding: const EdgeInsets.all(12), child: Text(controller.error.value!, style: TextStyle(color: t.danger))),
          Expanded(
            child: RefreshIndicator(
              onRefresh: controller.load,
              child: controller.loading.value && controller.items.isEmpty
                  ? ListView(children: const [SizedBox(height: 120), Center(child: CircularProgressIndicator())])
                  : controller.items.isEmpty
                      ? ListView(children: [Padding(padding: const EdgeInsets.all(32), child: Text(controller.emptyText, textAlign: TextAlign.center, style: TextStyle(color: t.slate)))])
                      : ListView(
                          padding: const EdgeInsets.fromLTRB(16, 4, 16, 24),
                          children: [
                            for (final (i, c) in controller.items.indexed)
                              Reveal(
                                index: i,
                                child: Padding(
                                  padding: const EdgeInsets.only(bottom: 10),
                                  child: GestureDetector(
                                    key: Key('conv-${c.id}'),
                                    onTap: () => controller.open(c),
                                    child: GlassCard(
                                      padding: const EdgeInsets.all(14),
                                      radius: 18,
                                      child: Row(
                                        children: [
                                          CircleAvatar(
                                            backgroundColor: c.status == ConversationStatus.human ? t.hold : t.bookedSoft,
                                            child: Text(c.who.characters.first.toUpperCase(), style: TextStyle(color: c.status == ConversationStatus.human ? t.onBtn : t.booked, fontWeight: FontWeight.w800)),
                                          ),
                                          const SizedBox(width: 12),
                                          Expanded(
                                            child: Column(
                                              crossAxisAlignment: CrossAxisAlignment.start,
                                              children: [
                                                Row(
                                                  children: [
                                                    Expanded(child: Text(c.who, overflow: TextOverflow.ellipsis, style: const TextStyle(fontWeight: FontWeight.w700))),
                                                    _Badge(status: c.status),
                                                  ],
                                                ),
                                                if (c.preview != null) Text(c.preview!, maxLines: 1, overflow: TextOverflow.ellipsis, style: TextStyle(color: t.slate, fontSize: 13)),
                                                if (c.handoffReason != null && c.status == ConversationStatus.human) Text(c.handoffReason!, maxLines: 1, overflow: TextOverflow.ellipsis, style: TextStyle(color: t.hold, fontSize: 12)),
                                              ],
                                            ),
                                          ),
                                        ],
                                      ),
                                    ),
                                  ),
                                ),
                              ),
                          ],
                        ),
            ),
          ),
        ],
      ),
    );
  }
}

class _Badge extends StatelessWidget {
  const _Badge({required this.status});

  final ConversationStatus status;

  @override
  Widget build(BuildContext context) {
    final t = context.t;
    final (label, bg, fg) = switch (status) {
      ConversationStatus.human => ('Needs a person', t.holdSoft, t.hold),
      ConversationStatus.ai => ('Receptionist', t.bookedSoft, t.booked),
      ConversationStatus.resolved => ('Resolved', t.line.withValues(alpha: 0.5), t.slate),
    };
    return Container(
      margin: const EdgeInsets.only(left: 6),
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
      decoration: BoxDecoration(color: bg, borderRadius: BorderRadius.circular(20)),
      child: Text(label, style: TextStyle(fontSize: 11, fontWeight: FontWeight.w700, color: fg)),
    );
  }
}

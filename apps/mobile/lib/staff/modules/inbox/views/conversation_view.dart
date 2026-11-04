import 'package:flutter/material.dart';
import 'package:get/get.dart';

import '../../../../app/core/theme.dart';
import '../../../../app/core/time.dart';
import '../../../data/models/workspace_models.dart';
import '../controllers/conversation_controller.dart';

class ConversationView extends GetView<ConversationController> {
  const ConversationView({super.key});

  @override
  Widget build(BuildContext context) {
    final t = context.t;
    final c = controller;
    return Scaffold(
      appBar: AppBar(
        backgroundColor: t.surface.withValues(alpha: 0.7),
        scrolledUnderElevation: 0,
        title: Text(c.summary.who, style: const TextStyle(fontWeight: FontWeight.w800)),
        actions: [
          if (c.canReply)
            Obx(
              () => PopupMenuButton<String>(
                tooltip: 'Conversation actions',
                onSelected: (v) => v == 'resolve' ? c.resolve() : c.handBack(),
                itemBuilder: (_) => [
                  if (c.status != ConversationStatus.ai) const PopupMenuItem(value: 'back', child: Text('Hand back to receptionist')),
                  if (c.status != ConversationStatus.resolved) const PopupMenuItem(value: 'resolve', child: Text('Mark resolved')),
                ],
              ),
            ),
        ],
      ),
      body: Column(
        children: [
          Expanded(
            child: Obx(() {
              final d = c.detail.value;
              if (c.loading.value && d == null) return const Center(child: CircularProgressIndicator());
              if (d == null) return Center(child: Text(c.error.value ?? 'Could not load this conversation.', style: TextStyle(color: t.danger)));
              return ListView(
                controller: c.scroll,
                padding: const EdgeInsets.all(16),
                children: [
                  Text([d.summary.customerName, d.summary.customerEmail].whereType<String>().join(' · '), style: TextStyle(color: t.slate, fontSize: 13)),
                  const SizedBox(height: 10),
                  for (final m in d.messages) _Message(message: m, zone: c.zone.value),
                ],
              );
            }),
          ),
          Obx(() => c.error.value != null && c.detail.value != null ? Padding(padding: const EdgeInsets.fromLTRB(16, 0, 16, 8), child: Text(c.error.value!, style: TextStyle(color: t.danger))) : const SizedBox.shrink()),
          if (c.canReply)
            Container(
              padding: const EdgeInsets.fromLTRB(16, 8, 16, 12),
              decoration: BoxDecoration(color: t.surface.withValues(alpha: 0.8), border: Border(top: BorderSide(color: t.line))),
              child: SafeArea(
                top: false,
                child: Row(
                  children: [
                    Expanded(
                      child: TextField(
                        key: const Key('reply'),
                        controller: c.reply,
                        maxLength: 2000,
                        textInputAction: TextInputAction.send,
                        onSubmitted: (_) => c.send(),
                        decoration: InputDecoration(hintText: 'Reply as a team member', counterText: '', contentPadding: const EdgeInsets.symmetric(horizontal: 18, vertical: 12), border: OutlineInputBorder(borderRadius: BorderRadius.circular(28))),
                      ),
                    ),
                    const SizedBox(width: 8),
                    Obx(() => IconButton.filled(onPressed: c.sending.value ? null : c.send, tooltip: 'Send', icon: const Icon(Icons.arrow_upward_rounded))),
                  ],
                ),
              ),
            )
          else
            Padding(padding: EdgeInsets.fromLTRB(12, 12, 12, 12 + MediaQuery.paddingOf(context).bottom), child: Text('Your role can read conversations but not reply.', style: TextStyle(color: t.slate, fontSize: 13))),
        ],
      ),
    );
  }
}

class _Message extends StatelessWidget {
  const _Message({required this.message, required this.zone});

  final ChatMessage message;
  final String zone;

  @override
  Widget build(BuildContext context) {
    final t = context.t;
    final customer = message.role == 'customer';
    final staff = message.role == 'staff';
    return Padding(
      padding: const EdgeInsets.only(bottom: 10),
      child: Column(
        crossAxisAlignment: customer ? CrossAxisAlignment.end : CrossAxisAlignment.start,
        children: [
          Container(
            constraints: BoxConstraints(maxWidth: MediaQuery.sizeOf(context).width * 0.8),
            padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
            decoration: BoxDecoration(
              color: customer ? t.btn : (staff ? t.bookedSoft : t.surface),
              border: customer || staff ? null : Border.all(color: t.line),
              borderRadius: BorderRadius.circular(16),
            ),
            child: Text(message.content, style: TextStyle(color: customer ? t.onBtn : t.ink, height: 1.35)),
          ),
          Padding(
            padding: const EdgeInsets.only(top: 2),
            child: Text('${customer ? 'Customer' : (staff ? 'Team' : 'Receptionist')} · ${formatDateTime(message.createdAt, zone)}', style: TextStyle(color: t.slate, fontSize: 11)),
          ),
        ],
      ),
    );
  }
}

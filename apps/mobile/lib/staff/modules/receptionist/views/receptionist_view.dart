import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:get/get.dart';

import '../../../../app/core/theme.dart';
import '../../../../app/widgets/cards.dart';
import '../../../widgets/forms.dart';
import '../controllers/receptionist_controller.dart';

class ReceptionistView extends GetView<ReceptionistController> {
  const ReceptionistView({super.key});

  @override
  Widget build(BuildContext context) {
    final t = context.t;
    final c = controller;
    return Scaffold(
      appBar: AppBar(backgroundColor: t.surface.withValues(alpha: 0.7), scrolledUnderElevation: 0, title: const Text('Receptionist', style: TextStyle(fontWeight: FontWeight.w800))),
      body: Obx(() {
        final cfg = c.config.value;
        if (c.loading.value && cfg == null) return const Center(child: CircularProgressIndicator());
        if (cfg == null) return Center(child: Padding(padding: const EdgeInsets.all(24), child: Text(c.error.value ?? 'Could not load the receptionist.', style: TextStyle(color: t.danger))));
        return ListView(
          padding: EdgeInsets.fromLTRB(16, 16, 16, 16 + MediaQuery.paddingOf(context).bottom), // clear of the phone's navigation bar
          children: [
            FormNotice(c.error.value),
            Reveal(
              child: GlassCard(
                highlight: cfg.isPublished,
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(children: [
                      Container(width: 10, height: 10, decoration: BoxDecoration(shape: BoxShape.circle, color: cfg.isPublished ? t.booked : (cfg.status == 'paused' ? t.slate : t.hold))),
                      const SizedBox(width: 8),
                      Expanded(child: Text(c.statusText(cfg), style: const TextStyle(fontWeight: FontWeight.w700))),
                    ]),
                    const SizedBox(height: 6),
                    Row(children: [
                      Expanded(child: Text('Clinic code: ${c.slug.value}', style: TextStyle(color: t.slate, fontSize: 13))),
                      TextButton(onPressed: () => Clipboard.setData(ClipboardData(text: c.slug.value)), child: const Text('Copy')),
                    ]),
                    if (c.canEdit)
                      cfg.isPublished
                          ? OutlinedButton(onPressed: () => c.setPublished(false), child: const Text('Pause'))
                          : FilledButton(key: const Key('publish'), onPressed: () => c.setPublished(true), child: const Text('Publish')),
                  ],
                ),
              ),
            ),
            const SizedBox(height: 14),
            Reveal(
              index: 1,
              child: GlassCard(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Text('How it talks', style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w800)),
                    const SizedBox(height: 12),
                    FormInput(key: const Key('r-name'), label: 'Name', controller: c.name, enabled: c.canEdit),
                    const SizedBox(height: 12),
                    FormInput(key: const Key('r-greeting'), label: 'Greeting', controller: c.greeting, maxLines: 3, enabled: c.canEdit),
                    const SizedBox(height: 12),
                    DropdownButtonFormField<String>(
                      initialValue: c.tone.value,
                      decoration: const InputDecoration(labelText: 'Tone'),
                      items: [for (final tn in ReceptionistController.tones) DropdownMenuItem(value: tn, child: Text(tn[0].toUpperCase() + tn.substring(1)))],
                      onChanged: c.canEdit ? (v) => c.tone.value = v ?? c.tone.value : null,
                    ),
                    const SizedBox(height: 12),
                    FormInput(label: 'Language', controller: c.language, enabled: c.canEdit),
                    const SizedBox(height: 12),
                    FormInput(key: const Key('r-fallback'), label: "When it can't help", controller: c.fallback, maxLines: 2, enabled: c.canEdit),
                    const SizedBox(height: 12),
                    FormInput(label: 'When to hand over to a person (optional)', hint: 'For example: always hand over questions about refunds.', controller: c.handoff, maxLines: 3, enabled: c.canEdit),
                    if (c.canEdit) ...[
                      const SizedBox(height: 14),
                      Row(children: [
                        Expanded(child: BusyButton(label: 'Save changes', busy: c.saving.value, onPressed: c.save)),
                        if (c.saved.value) Padding(padding: const EdgeInsets.only(left: 12), child: Text('Saved', style: TextStyle(color: t.booked, fontWeight: FontWeight.w700))),
                      ]),
                    ] else
                      Padding(padding: const EdgeInsets.only(top: 10), child: Text('Only owners and admins can change the receptionist.', style: TextStyle(color: t.slate, fontSize: 13))),
                  ],
                ),
              ),
            ),
            if (c.canEdit) ...[const SizedBox(height: 14), Reveal(index: 2, child: _Preview(controller: c))],
            const SizedBox(height: 24),
          ],
        );
      }),
    );
  }
}

class _Preview extends StatelessWidget {
  const _Preview({required this.controller});

  final ReceptionistController controller;

  @override
  Widget build(BuildContext context) {
    final t = context.t;
    final c = controller;
    return GlassCard(
      child: Obx(
        () => Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Row(children: [
              Expanded(child: Text('Try ${c.name.text}', style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w800))),
              TextButton(onPressed: c.restartPreview, child: const Text('Start over')),
            ]),
            Container(
              padding: const EdgeInsets.all(10),
              decoration: BoxDecoration(color: t.holdSoft, borderRadius: BorderRadius.circular(10)),
              child: Text('This chat uses your real services and calendar. Appointments booked here are real.', style: TextStyle(color: t.hold, fontSize: 13)),
            ),
            const SizedBox(height: 10),
            Align(alignment: Alignment.centerLeft, child: _Bubble(text: c.greeting.text, mine: false)),
            for (final l in c.preview) Align(alignment: l.fromMe ? Alignment.centerRight : Alignment.centerLeft, child: _Bubble(text: l.text, mine: l.fromMe)),
            if (c.previewBusy.value) Padding(padding: const EdgeInsets.only(top: 6), child: Text('${c.name.text} is typing…', style: TextStyle(color: t.slate))),
            const SizedBox(height: 10),
            Row(children: [
              Expanded(child: TextField(key: const Key('preview-input'), controller: c.previewInput, maxLength: 1000, textInputAction: TextInputAction.send, onSubmitted: (_) => c.sendPreview(), decoration: const InputDecoration(hintText: 'Ask a question or book a time', counterText: ''))),
              const SizedBox(width: 8),
              IconButton.filled(onPressed: c.previewBusy.value ? null : c.sendPreview, tooltip: 'Send', icon: const Icon(Icons.arrow_upward_rounded)),
            ]),
          ],
        ),
      ),
    );
  }
}

class _Bubble extends StatelessWidget {
  const _Bubble({required this.text, required this.mine});

  final String text;
  final bool mine;

  @override
  Widget build(BuildContext context) {
    final t = context.t;
    return Container(
      margin: const EdgeInsets.only(bottom: 6),
      constraints: BoxConstraints(maxWidth: MediaQuery.sizeOf(context).width * 0.72),
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
      decoration: BoxDecoration(color: mine ? t.btn : t.bookedSoft, borderRadius: BorderRadius.circular(14)),
      child: Text(text, style: TextStyle(color: mine ? t.onBtn : t.ink)),
    );
  }
}

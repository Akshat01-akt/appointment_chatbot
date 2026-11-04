import 'package:flutter/material.dart';
import 'package:get/get.dart';

import '../../../../app/core/theme.dart';
import '../../../../app/core/time.dart';
import '../../../../app/widgets/cards.dart';
import '../../../widgets/forms.dart';
import '../controllers/calls_controller.dart';

const _languages = {'en': 'English', 'hi': 'Hindi'};

class CallsView extends GetView<CallsController> {
  const CallsView({super.key});

  @override
  Widget build(BuildContext context) {
    final t = context.t;
    final c = controller;
    return Scaffold(
      appBar: AppBar(backgroundColor: t.surface.withValues(alpha: 0.7), scrolledUnderElevation: 0, title: const Text('Calls', style: TextStyle(fontWeight: FontWeight.w800))),
      body: Obx(() {
        if (c.loading.value && c.log.value == null) return const Center(child: CircularProgressIndicator());
        return RefreshIndicator(
          onRefresh: c.load,
          child: ListView(
            physics: const AlwaysScrollableScrollPhysics(),
            padding: EdgeInsets.fromLTRB(16, 16, 16, 16 + MediaQuery.paddingOf(context).bottom), // clear of the phone's navigation bar
            children: [
              FormNotice(c.error.value),
              Reveal(
                child: GlassCard(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text('Phone numbers', style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w800)),
                      const SizedBox(height: 6),
                      Text('Patients who call these numbers talk to your receptionist. Calls are not recorded unless you turn recording on, and every caller hears they are speaking with an AI assistant.', style: TextStyle(color: t.slate, fontSize: 13)),
                      const SizedBox(height: 10),
                      if (c.lines.isEmpty) Text('No phone number connected yet.', style: TextStyle(color: t.slate)),
                      for (final l in c.lines)
                        Container(
                          margin: const EdgeInsets.only(top: 8),
                          padding: const EdgeInsets.all(12),
                          decoration: BoxDecoration(border: Border.all(color: t.line), borderRadius: BorderRadius.circular(14)),
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Row(children: [
                                Icon(Icons.call_rounded, size: 18, color: l.isActive ? t.booked : t.slate),
                                const SizedBox(width: 8),
                                Expanded(child: Text(l.phoneNumber, style: const TextStyle(fontWeight: FontWeight.w800))),
                                Text(_languages[l.language] ?? l.language, style: TextStyle(color: t.slate)),
                              ]),
                              Text(l.transferNumber != null ? 'Front desk: ${l.transferNumber}' : 'No front desk number: callers who need a person are told the team will call back', style: TextStyle(color: t.slate, fontSize: 13)),
                              if (c.canEdit) ...[
                                const SizedBox(height: 6),
                                Wrap(
                                  spacing: 8,
                                  crossAxisAlignment: WrapCrossAlignment.center,
                                  children: [
                                    DropdownButton<String>(
                                      key: Key('lang-${l.id}'),
                                      value: l.language,
                                      underline: const SizedBox.shrink(),
                                      onChanged: (v) => c.setLanguage(l, v ?? l.language),
                                      items: [for (final e in _languages.entries) DropdownMenuItem(value: e.key, child: Text(e.value))],
                                    ),
                                    Row(mainAxisSize: MainAxisSize.min, children: [const Text('Recording'), Switch(value: l.recordingEnabled, onChanged: (v) => c.setRecording(l, v))]),
                                    TextButton(onPressed: () => c.toggleActive(l), child: Text(l.isActive ? 'Pause' : 'Resume')),
                                    TextButton(onPressed: () => c.removeLine(l), style: TextButton.styleFrom(foregroundColor: t.danger), child: const Text('Remove')),
                                  ],
                                ),
                              ],
                            ],
                          ),
                        ),
                      if (c.canEdit) ...[
                        const SizedBox(height: 12),
                        if (!c.adding.value)
                          OutlinedButton.icon(key: const Key('add-number'), onPressed: () => c.adding.value = true, icon: const Icon(Icons.add_rounded), label: const Text('Add a number'))
                        else ...[
                          FormInput(key: const Key('phone'), label: 'Clinic phone number', hint: '+918012345678', controller: c.phone, keyboard: TextInputType.phone),
                          const SizedBox(height: 10),
                          FormInput(label: 'Front desk number (optional)', hint: '+918099999999', controller: c.transfer, keyboard: TextInputType.phone),
                          const SizedBox(height: 10),
                          DropdownButtonFormField<String>(initialValue: c.language.value, decoration: const InputDecoration(labelText: 'Language'), items: [for (final e in _languages.entries) DropdownMenuItem(value: e.key, child: Text(e.value))], onChanged: (v) => c.language.value = v ?? 'en'),
                          const SizedBox(height: 10),
                          Row(children: [
                            Expanded(child: FilledButton(onPressed: c.addLine, child: const Text('Add number'))),
                            const SizedBox(width: 8),
                            TextButton(onPressed: () => c.adding.value = false, child: const Text('Cancel')),
                          ]),
                        ],
                      ],
                    ],
                  ),
                ),
              ),
              const SizedBox(height: 14),
              Reveal(
                index: 1,
                child: GlassCard(
                  padding: const EdgeInsets.symmetric(vertical: 8),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Padding(
                        padding: const EdgeInsets.fromLTRB(16, 8, 16, 4),
                        child: Row(children: [
                          Expanded(child: Text('Call log', style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w800))),
                          if (c.log.value != null) Text('${c.log.value!.minutesThisMonth} call minutes this month', style: TextStyle(color: t.slate, fontSize: 12)),
                        ]),
                      ),
                      if (c.log.value?.calls.isEmpty ?? true) Padding(padding: const EdgeInsets.all(16), child: Text('No calls yet.', style: TextStyle(color: t.slate))),
                      for (final call in c.log.value?.calls ?? const [])
                        ExpansionTile(
                          key: Key('call-${call.id}'),
                          shape: const Border(),
                          collapsedShape: const Border(),
                          onExpansionChanged: (open) => open ? c.loadTranscript(call) : null,
                          leading: Container(width: 10, height: 10, decoration: BoxDecoration(shape: BoxShape.circle, color: switch (call.status) { 'emergency' => t.danger, 'handoff' => t.hold, _ => t.booked })),
                          title: Text(call.callerNumber, style: const TextStyle(fontWeight: FontWeight.w700)),
                          subtitle: Text('${formatDateTime(call.startedAt, c.zone.value)} · ${call.length} · ${call.statusText}', style: const TextStyle(fontSize: 12)),
                          children: [
                            Obx(() {
                              final rows = c.transcripts[call.id];
                              if (rows == null) return const Padding(padding: EdgeInsets.all(16), child: CircularProgressIndicator());
                              return Padding(
                                padding: const EdgeInsets.fromLTRB(16, 0, 16, 12),
                                child: Column(
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  children: [
                                    for (final m in rows)
                                      Padding(padding: const EdgeInsets.only(bottom: 6), child: Text.rich(TextSpan(children: [TextSpan(text: '${m.role == 'customer' ? 'Caller' : (m.role == 'staff' ? 'Staff' : 'Receptionist')}: ', style: const TextStyle(fontWeight: FontWeight.w700)), TextSpan(text: m.content)]))),
                                  ],
                                ),
                              );
                            }),
                          ],
                        ),
                    ],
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

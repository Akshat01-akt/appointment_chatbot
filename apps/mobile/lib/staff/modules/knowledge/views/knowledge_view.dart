import 'package:flutter/material.dart';
import 'package:get/get.dart';

import '../../../../app/core/theme.dart';
import '../../../../app/widgets/cards.dart';
import '../../../widgets/forms.dart';
import '../controllers/knowledge_controller.dart';

class KnowledgeView extends GetView<KnowledgeController> {
  const KnowledgeView({super.key});

  @override
  Widget build(BuildContext context) {
    final t = context.t;
    final c = controller;
    return Scaffold(
      appBar: AppBar(
        backgroundColor: t.surface.withValues(alpha: 0.7),
        scrolledUnderElevation: 0,
        title: const Text(
          'Knowledge',
          style: TextStyle(fontWeight: FontWeight.w800),
        ),
      ),
      floatingActionButton: c.canEdit
          ? FloatingActionButton.extended(
              key: const Key('add-knowledge'),
              onPressed: () => _add(context),
              icon: const Icon(Icons.add_rounded),
              label: const Text('Add knowledge'),
            )
          : null,
      body: Obx(() {
        if (c.loading.value && c.docs.isEmpty) {
          return const Center(child: CircularProgressIndicator());
        }
        return RefreshIndicator(
          onRefresh: c.load,
          child: ListView(
            physics: const AlwaysScrollableScrollPhysics(),
            padding: EdgeInsets.fromLTRB(16, 12, 16, 100 + MediaQuery.paddingOf(context).bottom),
            children: [
              Text(
                'What your receptionist knows. It answers only from this and your services, never from guesses.',
                style: TextStyle(color: t.slate),
              ),
              FormNotice(c.error.value),
              const SizedBox(height: 8),
              if (c.docs.isEmpty && !c.loading.value)
                GlassCard(
                  child: Text(
                    'Nothing here yet. Add the questions customers ask most, or your policies.',
                    style: TextStyle(color: t.slate),
                  ),
                ),
              for (final (i, d) in c.docs.indexed)
                Reveal(
                  index: i,
                  child: Padding(
                    padding: const EdgeInsets.only(bottom: 10),
                    child: GlassCard(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Row(
                            children: [
                              Expanded(
                                child: Text(
                                  d.title,
                                  maxLines: 2,
                                  overflow: TextOverflow.ellipsis,
                                  style: const TextStyle(
                                    fontWeight: FontWeight.w800,
                                  ),
                                ),
                              ),
                              _Status(status: d.status),
                            ],
                          ),
                          Text(
                            '${d.kindLabel} · ${d.chunkCount} ${d.chunkCount == 1 ? 'section' : 'sections'}',
                            style: TextStyle(color: t.slate, fontSize: 13),
                          ),
                          if (d.error != null)
                            Text(
                              d.error!,
                              style: TextStyle(color: t.danger, fontSize: 13),
                            ),
                          if (c.editingId.value == d.id) ...[
                            const SizedBox(height: 10),
                            FormInput(
                              key: const Key('edit-text'),
                              label: 'Content of ${d.title}',
                              controller: c.editText,
                              maxLines: 6,
                            ),
                            const SizedBox(height: 10),
                            Row(
                              children: [
                                FilledButton(
                                  onPressed: () => c.saveEdit(d),
                                  style: FilledButton.styleFrom(
                                    minimumSize: const Size(0, 42),
                                  ),
                                  child: const Text('Save and re-index'),
                                ),
                                const SizedBox(width: 8),
                                TextButton(
                                  onPressed: c.cancelEdit,
                                  child: const Text('Cancel'),
                                ),
                              ],
                            ),
                          ] else if (c.canEdit)
                            Wrap(
                              spacing: 8,
                              children: [
                                TextButton(
                                  onPressed: () => c.startEdit(d),
                                  child: const Text('Edit'),
                                ),
                                TextButton(
                                  onPressed: () => c.reindex(d),
                                  child: const Text('Re-index'),
                                ),
                                TextButton(
                                  onPressed: () => c.remove(d),
                                  style: TextButton.styleFrom(
                                    foregroundColor: t.danger,
                                  ),
                                  child: const Text('Delete'),
                                ),
                              ],
                            ),
                        ],
                      ),
                    ),
                  ),
                ),
              const SizedBox(height: 16),
              Text(
                'Test a question',
                style: Theme.of(
                  context,
                ).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w800),
              ),
              const SizedBox(height: 4),
              Text(
                'See which passages the receptionist would find for a customer question.',
                style: TextStyle(color: t.slate, fontSize: 13),
              ),
              const SizedBox(height: 10),
              Row(
                children: [
                  Expanded(
                    child: FormInput(
                      key: const Key('search'),
                      label: 'Customer question',
                      controller: c.query,
                      onSubmitted: (_) => c.search(),
                    ),
                  ),
                  const SizedBox(width: 8),
                  FilledButton(
                    onPressed: c.searching.value ? null : c.search,
                    child: const Text('Search'),
                  ),
                ],
              ),
              if (c.hits.value != null) ...[
                const SizedBox(height: 10),
                if (c.hits.value!.isEmpty)
                  GlassCard(
                    child: Text(
                      "Nothing found. The receptionist would say it doesn't know and offer a team member.",
                      style: TextStyle(color: t.slate),
                    ),
                  )
                else
                  for (final h in c.hits.value!)
                    Padding(
                      padding: const EdgeInsets.only(bottom: 8),
                      child: GlassCard(
                        radius: 14,
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              h.title,
                              style: const TextStyle(
                                fontWeight: FontWeight.w700,
                              ),
                            ),
                            const SizedBox(height: 4),
                            Text(h.text, style: TextStyle(color: t.slate)),
                          ],
                        ),
                      ),
                    ),
              ],
            ],
          ),
        );
      }),
    );
  }

  Future<void> _add(BuildContext context) async {
    final isFaq = true.obs;
    final a = TextEditingController();
    final b = TextEditingController();
    await Get.bottomSheet<void>(
      Builder(
        builder: (context) {
          return SheetFrame(
            child: SingleChildScrollView(
              child: Obx(
                () => Column(
                  mainAxisSize: MainAxisSize.min,
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    SegmentedButton<bool>(
                      segments: const [
                        ButtonSegment(
                          value: true,
                          label: Text('Question and answer'),
                        ),
                        ButtonSegment(value: false, label: Text('Text')),
                      ],
                      selected: {isFaq.value},
                      onSelectionChanged: (s) => isFaq.value = s.first,
                    ),
                    const SizedBox(height: 14),
                    FormInput(
                      key: const Key('k-first'),
                      label: isFaq.value ? 'Question' : 'Title',
                      controller: a,
                    ),
                    const SizedBox(height: 12),
                    FormInput(
                      key: const Key('k-second'),
                      label: isFaq.value ? 'Answer' : 'Text',
                      controller: b,
                      maxLines: 5,
                    ),
                    const SizedBox(height: 14),
                    FilledButton(
                      onPressed: () async {
                        final ok = isFaq.value
                            ? await controller.addFaq(a.text, b.text)
                            : await controller.addText(a.text, b.text);
                        if (ok) Get.back<void>();
                      },
                      child: const Text('Add'),
                    ),
                  ],
                ),
              ),
            ),
          );
        },
      ),
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
    );
    a.dispose();
    b.dispose();
  }
}

class _Status extends StatelessWidget {
  const _Status({required this.status});

  final String status;

  @override
  Widget build(BuildContext context) {
    final t = context.t;
    final (label, bg, fg) = switch (status) {
      'ready' => ('Ready', t.bookedSoft, t.booked),
      'processing' => ('Processing', t.holdSoft, t.hold),
      _ => ('Failed', t.danger.withValues(alpha: 0.12), t.danger),
    };
    return Container(
      margin: const EdgeInsets.only(left: 8),
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
      decoration: BoxDecoration(
        color: bg,
        borderRadius: BorderRadius.circular(20),
      ),
      child: Text(
        label,
        style: TextStyle(fontSize: 12, fontWeight: FontWeight.w700, color: fg),
      ),
    );
  }
}

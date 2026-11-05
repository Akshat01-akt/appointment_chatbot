import 'package:flutter/material.dart';
import 'package:get/get.dart';

import '../../../core/theme.dart';
import '../../../data/models/chat_model.dart';
import '../../../routes/app_routes.dart';
import '../../../services/clinic_service.dart';
import '../../../widgets/cards.dart';
import '../../../widgets/chat_bits.dart';
import '../controllers/home_controller.dart';

/// The "Book a visit" tab: talk to Maya by typing, or go to the step-by-step form.
class HomeView extends GetView<HomeController> {
  const HomeView({super.key});

  @override
  Widget build(BuildContext context) {
    final t = context.t;
    return SafeArea(
      bottom: false,
      child: Column(
        children: [
          Expanded(
            child: Obx(() => controller.lines.isEmpty ? _Hero(onTap: controller.send) : _Thread(controller: controller)),
          ),
          Obx(
            () => controller.problem.value == null
                ? const SizedBox.shrink()
                : Container(
                    width: double.infinity,
                    margin: const EdgeInsets.fromLTRB(16, 0, 16, 8),
                    padding: const EdgeInsets.all(12),
                    decoration: BoxDecoration(color: t.danger.withValues(alpha: 0.12), borderRadius: BorderRadius.circular(12)),
                    child: Text(controller.problem.value!, style: TextStyle(color: t.danger)),
                  ),
          ),
          Container(
            padding: const EdgeInsets.fromLTRB(16, 8, 16, 12),
            decoration: BoxDecoration(color: t.surface.withValues(alpha: 0.7), border: Border(top: BorderSide(color: t.line))),
            child: Row(
              children: [
                Expanded(
                  child: TextField(
                    key: const Key('chat-field'),
                    controller: controller.input,
                    maxLength: 1000,
                    textInputAction: TextInputAction.send,
                    onSubmitted: (_) => controller.sendInput(),
                    decoration: InputDecoration(
                      hintText: 'For example: I have a skin rash',
                      counterText: '',
                      contentPadding: const EdgeInsets.symmetric(horizontal: 18, vertical: 12),
                      border: OutlineInputBorder(borderRadius: BorderRadius.circular(28), borderSide: BorderSide(color: t.line)),
                      enabledBorder: OutlineInputBorder(borderRadius: BorderRadius.circular(28), borderSide: BorderSide(color: t.line)),
                    ),
                  ),
                ),
                const SizedBox(width: 8),
                IconButton.outlined(key: const Key('chat-mic'), onPressed: () => Get.toNamed<void>(AppRoutes.voice), tooltip: 'Talk to Maya', style: IconButton.styleFrom(minimumSize: const Size(48, 48)), icon: const Icon(Icons.mic_rounded)),
                const SizedBox(width: 8),
                Obx(
                  () => Pressable(
                    child: IconButton.filled(
                      onPressed: controller.busy.value ? null : controller.sendInput,
                      tooltip: 'Send',
                      style: IconButton.styleFrom(backgroundColor: t.btn, foregroundColor: t.onBtn, minimumSize: const Size(48, 48)),
                      icon: const Icon(Icons.arrow_upward_rounded),
                    ),
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class _Thread extends StatelessWidget {
  const _Thread({required this.controller});

  final HomeController controller;

  @override
  Widget build(BuildContext context) {
    final t = context.t;
    return ListView(
      controller: controller.scroll,
      padding: const EdgeInsets.fromLTRB(16, 12, 16, 8),
      children: [
        Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [
            Text('Chat with Maya', style: Theme.of(context).textTheme.titleLarge?.copyWith(fontWeight: FontWeight.w800)),
            Row(children: [
              IconButton(key: const Key('thread-mic'), tooltip: 'Talk to Maya', onPressed: () => Get.toNamed<void>(AppRoutes.voice), icon: const Icon(Icons.mic_rounded)),
              TextButton(onPressed: () => Get.toNamed<void>(AppRoutes.book), child: const Text('Book without chat')),
            ]),
          ],
        ),
        const SizedBox(height: 8),
        Bubble(line: ChatLine(id: 'hello', from: 'maya', text: controller.greeting)),
        for (final l in controller.lines) ...[const SizedBox(height: 8), Bubble(key: ValueKey(l.id), line: l)],
        if (controller.busy.value)
          Padding(
            padding: const EdgeInsets.only(top: 12),
            child: Row(children: [Text('Maya is thinking', style: TextStyle(color: t.slate)), const SizedBox(width: 8), const TypingDots()]),
          ),
        if (controller.human.value)
          Container(
            margin: const EdgeInsets.only(top: 12),
            padding: const EdgeInsets.all(12),
            decoration: BoxDecoration(borderRadius: BorderRadius.circular(14), border: Border.all(color: t.line)),
            child: Text('A team member has this chat. Keep the app open and their reply will appear here.', style: TextStyle(color: t.slate)),
          ),
        TextButton(onPressed: controller.startOver, child: const Text('Start a new chat')),
      ],
    );
  }
}

class _Hero extends StatelessWidget {
  const _Hero({required this.onTap});

  final ValueChanged<String> onTap;

  @override
  Widget build(BuildContext context) {
    final t = context.t;
    final catalog = Get.find<ClinicService>().catalog;
    return ListView(
      padding: const EdgeInsets.all(24),
      children: [
        const SizedBox(height: 12),
        const Reveal(child: Center(child: _MayaOrb())),
        const SizedBox(height: 20),
        Reveal(
          index: 1,
          child: ShaderMask(
            shaderCallback: (r) => LinearGradient(colors: [t.ink, t.booked, Tokens.violet]).createShader(r),
            child: Text(
              'How can we help you today?',
              textAlign: TextAlign.center,
              style: Theme.of(context).textTheme.headlineMedium?.copyWith(fontWeight: FontWeight.w800, color: Colors.white),
            ),
          ),
        ),
        const SizedBox(height: 8),
        Reveal(index: 2, child: Text("Tell Maya what you need and she'll find the right doctor and a time.", textAlign: TextAlign.center, style: TextStyle(color: t.slate, fontSize: 15))),
        const SizedBox(height: 20),
        Reveal(
          index: 3,
          child: Wrap(
            alignment: WrapAlignment.center,
            spacing: 8,
            runSpacing: 8,
            children: [for (final s in const ['I have a skin rash', 'Book a check-up', 'What are your hours?']) ActionChip(label: Text(s), onPressed: () => onTap(s))],
          ),
        ),
        const SizedBox(height: 20),
        Reveal(
          index: 4,
          child: Pressable(
            child: FilledButton.icon(key: const Key('talk-to-maya'), onPressed: () => Get.toNamed<void>(AppRoutes.voice), icon: const Icon(Icons.mic_rounded), label: const Text('Talk to Maya')),
          ),
        ),
        const SizedBox(height: 8),
        Reveal(
          index: 4,
          child: Pressable(
            child: OutlinedButton.icon(onPressed: () => Get.toNamed<void>(AppRoutes.book), icon: const Icon(Icons.event_available_rounded), label: const Text('Book without chat')),
          ),
        ),
        Obx(() {
          final doctors = catalog.value?.doctors ?? const [];
          if (doctors.isEmpty) return const SizedBox.shrink();
          return Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const SizedBox(height: 28),
              Text('Our doctors', style: TextStyle(fontWeight: FontWeight.w700, color: t.slate)),
              const SizedBox(height: 8),
              for (final (i, d) in doctors.indexed)
                Reveal(
                  index: 5 + i,
                  child: Padding(
                    padding: const EdgeInsets.only(bottom: 8),
                    child: TiltCard(
                      maxDegrees: 4,
                      child: GlassCard(
                        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
                        radius: 16,
                        child: Row(
                          children: [
                            CircleAvatar(backgroundColor: t.bookedSoft, child: Text(d.name.replaceFirst('Dr ', '').characters.first, style: TextStyle(color: t.booked, fontWeight: FontWeight.w800))),
                            const SizedBox(width: 12),
                            Expanded(
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Text(d.name, style: const TextStyle(fontWeight: FontWeight.w700)),
                                  if (d.subtitle.isNotEmpty) Text(d.subtitle, style: TextStyle(color: t.slate, fontSize: 13)),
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
          );
        }),
      ],
    );
  }
}

/// Maya's avatar: a gradient orb that breathes slowly.
class _MayaOrb extends StatefulWidget {
  const _MayaOrb();

  @override
  State<_MayaOrb> createState() => _MayaOrbState();
}

class _MayaOrbState extends State<_MayaOrb> with SingleTickerProviderStateMixin {
  late final AnimationController _c = AnimationController(vsync: this, duration: const Duration(seconds: 3))..repeat(reverse: true);

  @override
  void dispose() {
    _c.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final t = context.t;
    return AnimatedBuilder(
      animation: _c,
      builder: (context, _) {
        final v = Curves.easeInOut.transform(_c.value);
        return Container(
          width: 84 + 6 * v,
          height: 84 + 6 * v,
          decoration: BoxDecoration(
            shape: BoxShape.circle,
            gradient: RadialGradient(center: const Alignment(-0.4, -0.4), colors: [Colors.white.withValues(alpha: 0.9), t.booked, Tokens.violet], stops: const [0, 0.35, 1]),
            boxShadow: [BoxShadow(color: t.booked.withValues(alpha: 0.35 + 0.2 * v), blurRadius: 30 + 14 * v, spreadRadius: -4)],
          ),
        );
      },
    );
  }
}

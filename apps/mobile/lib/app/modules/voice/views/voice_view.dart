import 'package:flutter/material.dart';
import 'package:get/get.dart';

import '../../../core/theme.dart';
import '../../../widgets/cards.dart';
import '../controllers/voice_controller.dart';

/// Full-screen spoken conversation with Maya: a big orb that shows whether she is listening, thinking or speaking.
class VoiceView extends GetView<VoiceController> {
  const VoiceView({super.key});

  static String label(VoiceState s) => switch (s) {
        VoiceState.starting => 'Getting ready…',
        VoiceState.listening => "I'm listening. Tap when you're done.",
        VoiceState.thinking => 'Maya is thinking…',
        VoiceState.speaking => 'Maya is speaking. Tap to interrupt.',
        VoiceState.paused => 'Tap the microphone to talk',
        VoiceState.unavailable => 'Voice is not available',
      };

  @override
  Widget build(BuildContext context) {
    final t = context.t;
    return Scaffold(
      appBar: AppBar(
        backgroundColor: Colors.transparent,
        scrolledUnderElevation: 0,
        leading: IconButton(key: const Key('voice-close'), tooltip: 'Back to chat', onPressed: controller.end, icon: const Icon(Icons.keyboard_arrow_down_rounded, size: 30)),
        title: Text(controller.clinicName, style: const TextStyle(fontWeight: FontWeight.w800)),
        actions: [
          Obx(
            () => Padding(
              padding: const EdgeInsets.only(right: 8),
              child: ActionChip(
                key: const Key('voice-language'),
                avatar: const Icon(Icons.translate_rounded, size: 18),
                label: Text(controller.hindi ? 'हिन्दी' : 'English'),
                onPressed: controller.toggleLanguage,
              ),
            ),
          ),
        ],
      ),
      body: SafeArea(
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 24),
          child: Column(
            children: [
              const Spacer(),
              Obx(() => _Orb(state: controller.state.value, onTap: controller.tapOrb)),
              const SizedBox(height: 28),
              Obx(() => Text(label(controller.state.value), key: const Key('voice-status'), textAlign: TextAlign.center, style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700))),
              const SizedBox(height: 16),
              Obx(() {
                final heard = controller.heard.value;
                final said = controller.said.value;
                final showHeard = heard.isNotEmpty && (controller.state.value == VoiceState.listening || controller.state.value == VoiceState.thinking);
                final text = showHeard ? heard : said;
                if (text.isEmpty) return const SizedBox.shrink();
                return GlassCard(
                  child: ConstrainedBox(
                    constraints: BoxConstraints(maxHeight: MediaQuery.sizeOf(context).height * 0.28),
                    child: SingleChildScrollView(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(showHeard ? 'You' : 'Maya', style: TextStyle(color: t.slate, fontWeight: FontWeight.w700, fontSize: 12)),
                          const SizedBox(height: 4),
                          Text(text, key: const Key('voice-text'), style: const TextStyle(fontSize: 16, height: 1.4)),
                        ],
                      ),
                    ),
                  ),
                );
              }),
              Obx(
                () => controller.notice.value == null
                    ? const SizedBox.shrink()
                    : Padding(padding: const EdgeInsets.only(top: 12), child: Text(controller.notice.value!, key: const Key('voice-notice'), textAlign: TextAlign.center, style: TextStyle(color: t.slate))),
              ),
              const Spacer(),
              Padding(
                padding: const EdgeInsets.only(bottom: 16),
                child: Row(
                  mainAxisAlignment: MainAxisAlignment.center,
                  children: [
                    OutlinedButton.icon(key: const Key('voice-keyboard'), onPressed: controller.end, icon: const Icon(Icons.keyboard_alt_outlined), label: const Text('Use keyboard')),
                    const SizedBox(width: 12),
                    FilledButton.icon(
                      key: const Key('voice-end'),
                      onPressed: controller.end,
                      style: FilledButton.styleFrom(backgroundColor: t.danger, foregroundColor: Colors.white),
                      icon: const Icon(Icons.call_end_rounded),
                      label: const Text('End'),
                    ),
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _Orb extends StatefulWidget {
  const _Orb({required this.state, required this.onTap});

  final VoiceState state;
  final VoidCallback onTap;

  @override
  State<_Orb> createState() => _OrbState();
}

class _OrbState extends State<_Orb> with SingleTickerProviderStateMixin {
  late final AnimationController _c = AnimationController(vsync: this, duration: const Duration(milliseconds: 1400))..repeat(reverse: true);

  @override
  void dispose() {
    _c.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final t = context.t;
    final active = widget.state == VoiceState.listening || widget.state == VoiceState.speaking;
    final icon = switch (widget.state) {
      VoiceState.listening => Icons.mic_rounded,
      VoiceState.speaking => Icons.graphic_eq_rounded,
      VoiceState.thinking || VoiceState.starting => Icons.more_horiz_rounded,
      VoiceState.paused => Icons.mic_none_rounded,
      VoiceState.unavailable => Icons.mic_off_rounded,
    };
    return Semantics(
      button: true,
      label: VoiceView.label(widget.state),
      child: GestureDetector(
        key: const Key('voice-orb'),
        onTap: widget.onTap,
        child: AnimatedBuilder(
          animation: _c,
          builder: (context, _) {
            final v = active ? Curves.easeInOut.transform(_c.value) : 0.0;
            return Container(
              width: 150 + 22 * v,
              height: 150 + 22 * v,
              decoration: BoxDecoration(
                shape: BoxShape.circle,
                gradient: RadialGradient(center: const Alignment(-0.4, -0.4), colors: [Colors.white.withValues(alpha: 0.9), widget.state == VoiceState.unavailable ? t.slate : t.booked, Tokens.violet], stops: const [0, 0.35, 1]),
                boxShadow: [BoxShadow(color: t.booked.withValues(alpha: 0.3 + 0.3 * v), blurRadius: 36 + 24 * v, spreadRadius: -4 + 8 * v)],
              ),
              child: Icon(icon, size: 56, color: Colors.white),
            );
          },
        ),
      ),
    );
  }
}

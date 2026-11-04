import 'package:flutter/material.dart';

import '../core/theme.dart';
import '../data/models/chat_model.dart';

/// One chat message. Pops in from its own side with a spring.
class Bubble extends StatelessWidget {
  const Bubble({super.key, required this.line});

  final ChatLine line;

  @override
  Widget build(BuildContext context) {
    final t = context.t;
    final mine = line.from == 'me';
    final team = line.from == 'team';
    return TweenAnimationBuilder<double>(
      tween: Tween(begin: 0, end: 1),
      duration: const Duration(milliseconds: 380),
      curve: Curves.easeOutBack,
      builder: (context, v, child) => Opacity(
        opacity: v.clamp(0, 1),
        child: Transform.scale(scale: 0.92 + 0.08 * v, alignment: mine ? Alignment.bottomRight : Alignment.bottomLeft, child: child),
      ),
      child: Align(
        alignment: mine ? Alignment.centerRight : Alignment.centerLeft,
        child: Column(
          crossAxisAlignment: mine ? CrossAxisAlignment.end : CrossAxisAlignment.start,
          children: [
            if (team) Padding(padding: const EdgeInsets.only(left: 4, bottom: 2), child: Text('Team', style: TextStyle(fontSize: 12, color: t.slate, fontWeight: FontWeight.w600))),
            Container(
              constraints: BoxConstraints(maxWidth: MediaQuery.sizeOf(context).width * 0.8),
              padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
              decoration: BoxDecoration(
                color: mine ? t.btn : (team ? t.holdSoft : t.bookedSoft),
                borderRadius: BorderRadius.only(
                  topLeft: const Radius.circular(18),
                  topRight: const Radius.circular(18),
                  bottomLeft: Radius.circular(mine ? 18 : 5),
                  bottomRight: Radius.circular(mine ? 5 : 18),
                ),
              ),
              child: Text(line.text, style: TextStyle(color: mine ? t.onBtn : t.ink, fontSize: 15, height: 1.35)),
            ),
          ],
        ),
      ),
    );
  }
}

/// Three bouncing dots, shown while Maya is answering.
class TypingDots extends StatefulWidget {
  const TypingDots({super.key});

  @override
  State<TypingDots> createState() => _TypingDotsState();
}

class _TypingDotsState extends State<TypingDots> with SingleTickerProviderStateMixin {
  late final AnimationController _c = AnimationController(vsync: this, duration: const Duration(milliseconds: 1000))..repeat();

  @override
  void dispose() {
    _c.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final colour = context.t.slate;
    return AnimatedBuilder(
      animation: _c,
      builder: (context, _) => Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          for (var i = 0; i < 3; i++)
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 2),
              child: Transform.translate(
                offset: Offset(0, -4 * _bounce((_c.value + i * -0.15) % 1)),
                child: Container(width: 6, height: 6, decoration: BoxDecoration(color: colour, shape: BoxShape.circle)),
              ),
            ),
        ],
      ),
    );
  }

  double _bounce(double x) => x < 0.3 ? x / 0.3 : (x < 0.6 ? 1 - (x - 0.3) / 0.3 : 0);
}

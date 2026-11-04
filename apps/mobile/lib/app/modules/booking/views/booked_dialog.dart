import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:get/get.dart';

import '../../../core/theme.dart';
import '../../../core/time.dart';
import '../../../data/models/patient_model.dart';
import '../../../widgets/background.dart';

/// "You're booked": a tick that pops in with a confetti burst behind it.
class BookedDialog extends StatelessWidget {
  const BookedDialog({super.key, required this.visit, required this.zone, required this.email});

  final PatientAppointment visit;
  final String zone;
  final String email;

  @override
  Widget build(BuildContext context) {
    final t = context.t;
    return Dialog(
      backgroundColor: t.surface,
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(28)),
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            SizedBox(height: 96, width: 96, child: _Burst(colour: t.booked, child: Container(decoration: BoxDecoration(color: t.bookedSoft, shape: BoxShape.circle, border: Border.all(color: t.booked, width: 3)), child: Icon(Icons.check_rounded, color: t.booked, size: 52)))),
            const SizedBox(height: 12),
            Text("You're booked", style: Theme.of(context).textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w800)),
            if (email.isNotEmpty) Padding(padding: const EdgeInsets.only(top: 4), child: Text("We've emailed the details to $email.", textAlign: TextAlign.center, style: TextStyle(color: t.slate))),
            const SizedBox(height: 16),
            Container(
              width: double.infinity,
              padding: const EdgeInsets.all(14),
              decoration: BoxDecoration(borderRadius: BorderRadius.circular(16), border: Border.all(color: t.line)),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(visit.serviceName, style: const TextStyle(fontWeight: FontWeight.w700)),
                  Text(visit.doctorName),
                  Text(formatDateTime(visit.startAt, zone), style: TextStyle(color: t.slate)),
                ],
              ),
            ),
            const SizedBox(height: 16),
            SizedBox(width: double.infinity, child: FilledButton(onPressed: () => Get.back<bool>(result: false), child: const Text('See my appointments'))),
            const SizedBox(height: 8),
            SizedBox(width: double.infinity, child: OutlinedButton(onPressed: () => Get.back<bool>(result: true), child: const Text('Book another visit'))),
          ],
        ),
      ),
    );
  }
}

class _Burst extends StatefulWidget {
  const _Burst({required this.child, required this.colour});

  final Widget child;
  final Color colour;

  @override
  State<_Burst> createState() => _BurstState();
}

class _BurstState extends State<_Burst> with SingleTickerProviderStateMixin {
  late final AnimationController _c = AnimationController(vsync: this, duration: const Duration(milliseconds: 1200));

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (!_c.isAnimating && _c.value == 0) {
      if (reduceMotion(context)) {
        _c.value = 1;
      } else {
        _c.forward();
      }
    }
  }

  @override
  void dispose() {
    _c.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: _c,
      builder: (context, child) {
        final pop = Curves.elasticOut.transform(math.min(1, _c.value * 1.6));
        return Stack(
          clipBehavior: Clip.none,
          alignment: Alignment.center,
          children: [
            Positioned.fill(child: CustomPaint(painter: _ConfettiPainter(progress: _c.value, colours: [widget.colour, Tokens.violet, const Color(0xFFF0BC4F)]), size: Size.infinite)),
            Transform.scale(scale: pop, child: child),
          ],
        );
      },
      child: widget.child,
    );
  }
}

class _ConfettiPainter extends CustomPainter {
  _ConfettiPainter({required this.progress, required this.colours});

  final double progress;
  final List<Color> colours;

  @override
  void paint(Canvas canvas, Size size) {
    if (progress >= 1) return;
    final centre = size.center(Offset.zero);
    final eased = Curves.easeOutCubic.transform(progress);
    for (var i = 0; i < 16; i++) {
      final angle = i * math.pi * 2 / 16;
      final distance = (60 + (i % 4) * 16) * eased;
      final p = centre + Offset(math.cos(angle), math.sin(angle)) * distance;
      final paint = Paint()..color = colours[i % 3].withValues(alpha: (1 - progress).clamp(0, 1));
      canvas.save();
      canvas.translate(p.dx, p.dy);
      canvas.rotate(progress * 6 + i);
      if (i % 3 == 1) {
        canvas.drawCircle(Offset.zero, 4, paint);
      } else {
        canvas.drawRRect(RRect.fromRectAndRadius(const Rect.fromLTWH(-4, -4, 8, 8), const Radius.circular(2)), paint);
      }
      canvas.restore();
    }
  }

  @override
  bool shouldRepaint(_ConfettiPainter old) => old.progress != progress;
}

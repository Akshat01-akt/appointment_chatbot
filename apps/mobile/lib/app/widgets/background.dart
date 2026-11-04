import 'dart:math' as math;

import 'package:flutter/material.dart';

import '../core/theme.dart';

bool reduceMotion(BuildContext context) => MediaQuery.maybeOf(context)?.disableAnimations ?? false;

/// The page backdrop: slow drifting colour fields over a faint dot grid. A touch nudges the fields a little
/// the other way, which is what gives the screens their sense of depth. Stands still under reduced motion.
class AnimatedBackdrop extends StatefulWidget {
  const AnimatedBackdrop({super.key, required this.child});

  final Widget child;

  @override
  State<AnimatedBackdrop> createState() => _AnimatedBackdropState();
}

class _AnimatedBackdropState extends State<AnimatedBackdrop> with SingleTickerProviderStateMixin {
  late final AnimationController _drift = AnimationController(vsync: this, duration: const Duration(seconds: 40));
  Offset _touch = Offset.zero; // -1..1 across the screen

  @override
  void initState() {
    super.initState();
    _drift.repeat();
  }

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (reduceMotion(context)) {
      _drift.stop();
    } else if (!_drift.isAnimating) {
      _drift.repeat();
    }
  }

  @override
  void dispose() {
    _drift.dispose();
    super.dispose();
  }

  void _onPointer(PointerEvent e, Size size) {
    if (reduceMotion(context)) return;
    setState(() => _touch = Offset((e.position.dx / size.width) * 2 - 1, (e.position.dy / size.height) * 2 - 1));
  }

  @override
  Widget build(BuildContext context) {
    final t = context.t;
    final dark = Theme.of(context).brightness == Brightness.dark;
    final size = MediaQuery.sizeOf(context);
    final strength = dark ? 0.2 : 0.55;
    return Listener(
      behavior: HitTestBehavior.translucent,
      onPointerDown: (e) => _onPointer(e, size),
      onPointerMove: (e) => _onPointer(e, size),
      child: ColoredBox(
        color: t.bg,
        child: Stack(
          fit: StackFit.expand,
          children: [
            RepaintBoundary(
              child: AnimatedBuilder(
                animation: _drift,
                builder: (context, _) => CustomPaint(
                  painter: _FieldsPainter(
                    phase: _drift.value * 2 * math.pi,
                    touch: _touch,
                    strength: strength,
                    colours: [t.booked, const Color(0xFFA9CDF2), Tokens.violet],
                    dot: t.ink.withValues(alpha: 0.07),
                  ),
                  size: Size.infinite,
                ),
              ),
            ),
            widget.child,
          ],
        ),
      ),
    );
  }
}

class _FieldsPainter extends CustomPainter {
  _FieldsPainter({required this.phase, required this.touch, required this.strength, required this.colours, required this.dot});

  final double phase;
  final Offset touch;
  final double strength;
  final List<Color> colours;
  final Color dot;

  @override
  void paint(Canvas canvas, Size size) {
    final big = size.longestSide;
    const anchors = [Offset(0.1, 0.05), Offset(0.95, 0.35), Offset(0.4, 0.95)];
    for (var i = 0; i < 3; i++) {
      final wobble = Offset(math.sin(phase + i * 2.1), math.cos(phase * 1.0 + i * 1.3)) * (big * 0.05);
      final parallax = touch * -(14.0 + i * 8);
      final centre = Offset(size.width * anchors[i].dx, size.height * anchors[i].dy) + wobble + parallax;
      final radius = big * (0.5 - i * 0.04);
      final paint = Paint()
        ..shader = RadialGradient(colors: [colours[i].withValues(alpha: strength * 0.7), colours[i].withValues(alpha: 0)])
            .createShader(Rect.fromCircle(center: centre, radius: radius));
      canvas.drawCircle(centre, radius, paint);
    }
    final dots = Paint()..color = dot;
    for (double x = 14; x < size.width; x += 28) {
      for (double y = 14; y < size.height; y += 28) {
        canvas.drawCircle(Offset(x, y), 0.8, dots);
      }
    }
  }

  @override
  bool shouldRepaint(_FieldsPainter old) => old.phase != phase || old.touch != touch || old.strength != strength;
}

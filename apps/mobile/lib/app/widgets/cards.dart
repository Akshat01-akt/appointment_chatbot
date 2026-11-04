import 'dart:ui';

import 'package:flutter/material.dart';

import '../core/theme.dart';
import 'background.dart';

/// A frosted card: translucent surface, hairline border and a soft shadow.
class GlassCard extends StatelessWidget {
  const GlassCard({super.key, required this.child, this.padding = const EdgeInsets.all(16), this.radius = 20, this.highlight = false});

  final Widget child;
  final EdgeInsetsGeometry padding;
  final double radius;

  /// Draws the accent border, for a card that is ready for the next action.
  final bool highlight;

  @override
  Widget build(BuildContext context) {
    final t = context.t;
    return AnimatedContainer(
      duration: const Duration(milliseconds: 300),
      decoration: BoxDecoration(
        borderRadius: BorderRadius.circular(radius),
        boxShadow: [BoxShadow(color: t.ink.withValues(alpha: 0.12), blurRadius: 28, offset: const Offset(0, 14), spreadRadius: -14)],
      ),
      child: ClipRRect(
        borderRadius: BorderRadius.circular(radius),
        child: BackdropFilter(
          filter: ImageFilter.blur(sigmaX: 12, sigmaY: 12),
          child: AnimatedContainer(
            duration: const Duration(milliseconds: 300),
            padding: padding,
            decoration: BoxDecoration(
              color: t.surface.withValues(alpha: 0.82),
              borderRadius: BorderRadius.circular(radius),
              border: Border.all(color: highlight ? t.booked : t.line, width: highlight ? 1.6 : 1),
            ),
            // Lists, checkboxes and taps inside the card paint their ink on this Material, not behind the card's colour.
            child: Material(type: MaterialType.transparency, child: child),
          ),
        ),
      ),
    );
  }
}

/// Tilts toward the finger in perspective and slides a glare under it, then settles back.
/// Subtle on purpose (a few degrees), and it never takes the touch away from what is inside.
class TiltCard extends StatefulWidget {
  const TiltCard({super.key, required this.child, this.maxDegrees = 5});

  final Widget child;
  final double maxDegrees;

  @override
  State<TiltCard> createState() => _TiltCardState();
}

class _TiltCardState extends State<TiltCard> {
  Offset _tilt = Offset.zero; // -1..1 (x, y)
  bool _down = false;

  void _update(PointerEvent e) {
    final box = context.findRenderObject() as RenderBox?;
    if (box == null || !box.hasSize || reduceMotion(context)) return;
    final p = box.globalToLocal(e.position);
    setState(() {
      _down = true;
      _tilt = Offset((p.dx / box.size.width).clamp(0, 1) * 2 - 1, (p.dy / box.size.height).clamp(0, 1) * 2 - 1);
    });
  }

  void _release(PointerEvent _) => setState(() {
        _down = false;
        _tilt = Offset.zero;
      });

  @override
  Widget build(BuildContext context) {
    final deg = widget.maxDegrees * 3.14159265 / 180;
    return Listener(
      onPointerDown: _update,
      onPointerMove: _update,
      onPointerUp: _release,
      onPointerCancel: _release,
      child: TweenAnimationBuilder<Offset>(
        tween: Tween(begin: Offset.zero, end: _tilt),
        duration: Duration(milliseconds: _down ? 90 : 380),
        curve: _down ? Curves.easeOut : Curves.easeOutBack,
        builder: (context, v, child) => Transform(
          alignment: Alignment.center,
          transform: Matrix4.identity()
            ..setEntry(3, 2, 0.0012)
            ..rotateX(-v.dy * deg)
            ..rotateY(v.dx * deg),
          child: Stack(
            fit: StackFit.passthrough, // the card keeps the size its parent gives it (a grid cell, a full-width row)
            children: [
              child!,
              Positioned.fill(
                child: IgnorePointer(
                  child: AnimatedOpacity(
                    opacity: _down ? 1 : 0,
                    duration: const Duration(milliseconds: 200),
                    child: DecoratedBox(
                      decoration: BoxDecoration(
                        borderRadius: BorderRadius.circular(20),
                        gradient: RadialGradient(
                          center: Alignment(v.dx, v.dy),
                          radius: 0.9,
                          colors: [context.t.booked.withValues(alpha: 0.16), Colors.transparent],
                        ),
                      ),
                    ),
                  ),
                ),
              ),
            ],
          ),
        ),
        child: widget.child,
      ),
    );
  }
}

/// Shrinks a little while pressed. Wrap any tappable; the child keeps its own tap handling.
class Pressable extends StatefulWidget {
  const Pressable({super.key, required this.child});

  final Widget child;

  @override
  State<Pressable> createState() => _PressableState();
}

class _PressableState extends State<Pressable> {
  bool _down = false;

  @override
  Widget build(BuildContext context) => Listener(
        onPointerDown: (_) => setState(() => _down = true),
        onPointerUp: (_) => setState(() => _down = false),
        onPointerCancel: (_) => setState(() => _down = false),
        child: AnimatedScale(
          scale: _down && !reduceMotion(context) ? 0.97 : 1,
          duration: const Duration(milliseconds: 120),
          curve: Curves.easeOut,
          child: widget.child,
        ),
      );
}

/// Fades and slides its child in once, [index] steps after the start, so lists arrive one after another.
class Reveal extends StatefulWidget {
  const Reveal({super.key, required this.child, this.index = 0});

  final Widget child;
  final int index;

  @override
  State<Reveal> createState() => _RevealState();
}

class _RevealState extends State<Reveal> with SingleTickerProviderStateMixin {
  late final AnimationController _c = AnimationController(vsync: this, duration: const Duration(milliseconds: 450));
  var _started = false;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (_started) return;
    _started = true;
    if (reduceMotion(context)) {
      _c.value = 1;
    } else {
      Future<void>.delayed(Duration(milliseconds: 60 * widget.index.clamp(0, 10)), () {
        if (mounted) _c.forward();
      });
    }
  }

  @override
  void dispose() {
    _c.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final curved = CurvedAnimation(parent: _c, curve: Curves.easeOutCubic);
    return FadeTransition(
      opacity: curved,
      child: SlideTransition(
        position: Tween(begin: const Offset(0, 0.06), end: Offset.zero).animate(curved),
        child: widget.child,
      ),
    );
  }
}

/// The rounded white box every bottom sheet sits in. It keeps clear of the phone's navigation bar, lifts above the
/// keyboard, and never grows taller than the free space, so a sheet can overflow neither the screen nor the keyboard.
/// Put a scrollable ([SingleChildScrollView]) inside it so long content scrolls.
class SheetFrame extends StatelessWidget {
  const SheetFrame({super.key, required this.child});

  final Widget child;

  @override
  Widget build(BuildContext context) {
    final media = MediaQuery.of(context);
    final keyboard = media.viewInsets.bottom;
    final free = media.size.height - keyboard - media.padding.top - 24;
    return Padding(
      padding: EdgeInsets.only(bottom: keyboard),
      child: Container(
        margin: EdgeInsets.fromLTRB(12, 12, 12, 12 + (keyboard > 0 ? 0 : media.padding.bottom)),
        padding: const EdgeInsets.all(20),
        constraints: BoxConstraints(maxHeight: free),
        decoration: BoxDecoration(color: context.t.surface, borderRadius: BorderRadius.circular(28)),
        child: child,
      ),
    );
  }
}


import 'package:flutter/material.dart';

import '../../../core/theme.dart';
import '../../../widgets/cards.dart';

enum StepStatus { locked, active, done }

/// One step of the booking form. Only the active step is open; a finished step shows its answer and a Change button.
class StepCard extends StatelessWidget {
  const StepCard({super.key, required this.index, required this.title, required this.state, required this.onEdit, required this.child, this.value});

  final int index;
  final String title;
  final String? value;
  final StepStatus state;
  final VoidCallback onEdit;
  final Widget child;

  @override
  Widget build(BuildContext context) {
    final t = context.t;
    final open = state == StepStatus.active;
    final done = state == StepStatus.done;
    return Reveal(
      index: index,
      child: Opacity(
        opacity: state == StepStatus.locked ? 0.6 : 1,
        child: Padding(
          padding: const EdgeInsets.only(bottom: 12),
          child: GlassCard(
            highlight: open,
            padding: EdgeInsets.zero,
            radius: 20,
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                InkWell(
                  onTap: done ? onEdit : null,
                  child: Padding(
                    padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
                    child: Row(
                      children: [
                        AnimatedContainer(
                          duration: const Duration(milliseconds: 300),
                          width: 28,
                          height: 28,
                          alignment: Alignment.center,
                          decoration: BoxDecoration(
                            shape: BoxShape.circle,
                            color: done ? t.booked : Colors.transparent,
                            border: Border.all(color: done || open ? t.booked : t.line, width: 2),
                          ),
                          child: done
                              ? Icon(Icons.check_rounded, size: 16, color: t.onBtn)
                              : Text('${index + 1}', style: TextStyle(fontWeight: FontWeight.w700, fontSize: 13, color: open ? t.booked : t.slate)),
                        ),
                        const SizedBox(width: 12),
                        Text(title, style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 15)),
                        if (done) ...[
                          const SizedBox(width: 8),
                          Expanded(child: Text(value ?? '', textAlign: TextAlign.end, overflow: TextOverflow.ellipsis, style: TextStyle(color: t.slate, fontSize: 13))),
                          const SizedBox(width: 8),
                          Text('Change', style: TextStyle(color: t.booked, fontWeight: FontWeight.w700, fontSize: 13)),
                        ],
                      ],
                    ),
                  ),
                ),
                AnimatedSize(
                  duration: const Duration(milliseconds: 300),
                  curve: Curves.easeOutCubic,
                  alignment: Alignment.topCenter,
                  child: open ? Padding(padding: const EdgeInsets.fromLTRB(16, 0, 16, 16), child: child) : const SizedBox(width: double.infinity),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

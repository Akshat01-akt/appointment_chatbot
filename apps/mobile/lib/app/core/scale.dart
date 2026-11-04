import 'dart:math' as math;

import 'package:flutter/widgets.dart';

/// A height that grows with the phone's text size setting. Use it for a fixed-height strip that holds text, so
/// larger text makes the strip taller instead of overflowing it. Never smaller than [base].
double textScaledHeight(BuildContext context, double base) => base * math.max(1.0, MediaQuery.textScalerOf(context).scale(1));

import 'package:flutter/material.dart';

/// The same colour tokens as the website, in light and dark.
@immutable
class Tokens extends ThemeExtension<Tokens> {
  const Tokens({
    required this.bg,
    required this.surface,
    required this.ink,
    required this.slate,
    required this.line,
    required this.booked,
    required this.bookedSoft,
    required this.btn,
    required this.onBtn,
    required this.hold,
    required this.holdSoft,
    required this.danger,
  });

  final Color bg, surface, ink, slate, line, booked, bookedSoft, btn, onBtn, hold, holdSoft, danger;

  static const light = Tokens(
    bg: Color(0xFFEAF5F2),
    surface: Color(0xFFFFFFFF),
    ink: Color(0xFF0E2230),
    slate: Color(0xFF566872),
    line: Color(0xFFD3DCE1),
    booked: Color(0xFF0B7A6B),
    bookedSoft: Color(0xFFDCF0EC),
    btn: Color(0xFF0E2230),
    onBtn: Color(0xFFFFFFFF),
    hold: Color(0xFF8A5F00),
    holdSoft: Color(0xFFFBEFD0),
    danger: Color(0xFFB4342B),
  );

  static const dark = Tokens(
    bg: Color(0xFF0B161E),
    surface: Color(0xFF112431),
    ink: Color(0xFFE8EFF2),
    slate: Color(0xFF9DB0BA),
    line: Color(0xFF25394A),
    booked: Color(0xFF45C9B4),
    bookedSoft: Color(0xFF123A3A),
    btn: Color(0xFF45C9B4),
    onBtn: Color(0xFF082A26),
    hold: Color(0xFFF0BC4F),
    holdSoft: Color(0xFF3A2D0F),
    danger: Color(0xFFFF8A80),
  );

  static const violet = Color(0xFF8B7CF6);

  @override
  Tokens copyWith() => this;

  @override
  Tokens lerp(ThemeExtension<Tokens>? other, double t) => t < 0.5 ? this : (other as Tokens? ?? this);
}

extension TokensX on BuildContext {
  Tokens get t => Theme.of(this).extension<Tokens>()!;
}

ThemeData buildTheme(Tokens t, Brightness brightness) {
  final scheme = ColorScheme.fromSeed(seedColor: t.booked, brightness: brightness).copyWith(
    primary: t.btn,
    onPrimary: t.onBtn,
    surface: t.surface,
    onSurface: t.ink,
    error: t.danger,
    outline: t.line,
  );
  final radius = BorderRadius.circular(12);
  return ThemeData(
    useMaterial3: true,
    brightness: brightness,
    colorScheme: scheme,
    scaffoldBackgroundColor: Colors.transparent, // the animated background shows through
    extensions: [t],
    textTheme: Typography.material2021().black.apply(bodyColor: t.ink, displayColor: t.ink).copyWith(),
    inputDecorationTheme: InputDecorationTheme(
      filled: true,
      fillColor: t.surface,
      border: OutlineInputBorder(borderRadius: radius, borderSide: BorderSide(color: t.line)),
      enabledBorder: OutlineInputBorder(borderRadius: radius, borderSide: BorderSide(color: t.line)),
      focusedBorder: OutlineInputBorder(borderRadius: radius, borderSide: BorderSide(color: t.booked, width: 2)),
    ),
    filledButtonTheme: FilledButtonThemeData(
      style: FilledButton.styleFrom(
        backgroundColor: t.btn,
        foregroundColor: t.onBtn,
        minimumSize: const Size(0, 48),
        shape: RoundedRectangleBorder(borderRadius: radius),
        textStyle: const TextStyle(fontWeight: FontWeight.w700, fontSize: 15),
      ),
    ),
    outlinedButtonTheme: OutlinedButtonThemeData(
      style: OutlinedButton.styleFrom(
        foregroundColor: t.ink,
        side: BorderSide(color: t.line),
        minimumSize: const Size(0, 48),
        shape: RoundedRectangleBorder(borderRadius: radius),
        textStyle: const TextStyle(fontWeight: FontWeight.w700, fontSize: 15),
      ),
    ),
    navigationBarTheme: NavigationBarThemeData(
      backgroundColor: t.surface.withValues(alpha: 0.85),
      indicatorColor: t.bookedSoft,
      labelTextStyle: WidgetStatePropertyAll(TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: t.ink)),
    ),
  );
}

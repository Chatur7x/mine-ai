import 'package:flutter/material.dart';

/// Colors taken from the StrataWatch Figma semantic variables
/// (cream / purple / restrained gold, plus the dark counterparts).
class StrataPalette extends ThemeExtension<StrataPalette> {
  const StrataPalette({
    required this.background,
    required this.surface,
    required this.surfaceAlt,
    required this.border,
    required this.ink,
    required this.muted,
    required this.accent,
    required this.accentSoft,
    required this.gold,
    required this.success,
    required this.mapGrid,
    required this.mapAccess,
    required this.mapAccessDash,
    required this.mapTunnel,
  });

  final Color background;
  final Color surface;
  final Color surfaceAlt;
  final Color border;
  final Color ink;
  final Color muted;
  final Color accent;
  final Color accentSoft;
  final Color gold;
  final Color success;
  final Color mapGrid;
  final Color mapAccess;
  final Color mapAccessDash;
  final Color mapTunnel;

  static const light = StrataPalette(
    background: Color(0xFFF7F3E9),
    surface: Color(0xFFFFFDF8),
    surfaceAlt: Color(0xFFF0EBDD),
    border: Color(0xFFE7E0D2),
    ink: Color(0xFF29233B),
    muted: Color(0xFF756F82),
    accent: Color(0xFF7056A8),
    accentSoft: Color(0xFFB8A0E6),
    gold: Color(0xFFC79B45),
    success: Color(0xFF347A61),
    mapGrid: Color(0xFFEAE4D9),
    mapAccess: Color(0xFFCFC8BA),
    mapAccessDash: Color(0xFFB9AEC9),
    mapTunnel: Color(0xFFEFE9DC),
  );

  static const dark = StrataPalette(
    background: Color(0xFF171521),
    surface: Color(0xFF211F2D),
    surfaceAlt: Color(0xFF2B2838),
    border: Color(0xFF3B3749),
    ink: Color(0xFFF6F1E8),
    muted: Color(0xFFB5AEC3),
    accent: Color(0xFFB8A0E6),
    accentSoft: Color(0xFFB8A0E6),
    gold: Color(0xFFE0BD70),
    success: Color(0xFF86C5A5),
    mapGrid: Color(0xFF302D3B),
    mapAccess: Color(0xFF4A4658),
    mapAccessDash: Color(0xFF8E85A8),
    mapTunnel: Color(0xFF333044),
  );

  @override
  StrataPalette copyWith({
    Color? background,
    Color? surface,
    Color? surfaceAlt,
    Color? border,
    Color? ink,
    Color? muted,
    Color? accent,
    Color? accentSoft,
    Color? gold,
    Color? success,
    Color? mapGrid,
    Color? mapAccess,
    Color? mapAccessDash,
    Color? mapTunnel,
  }) {
    return StrataPalette(
      background: background ?? this.background,
      surface: surface ?? this.surface,
      surfaceAlt: surfaceAlt ?? this.surfaceAlt,
      border: border ?? this.border,
      ink: ink ?? this.ink,
      muted: muted ?? this.muted,
      accent: accent ?? this.accent,
      accentSoft: accentSoft ?? this.accentSoft,
      gold: gold ?? this.gold,
      success: success ?? this.success,
      mapGrid: mapGrid ?? this.mapGrid,
      mapAccess: mapAccess ?? this.mapAccess,
      mapAccessDash: mapAccessDash ?? this.mapAccessDash,
      mapTunnel: mapTunnel ?? this.mapTunnel,
    );
  }

  @override
  StrataPalette lerp(ThemeExtension<StrataPalette>? other, double t) {
    if (other is! StrataPalette) return this;
    Color c(Color a, Color b) => Color.lerp(a, b, t)!;
    return StrataPalette(
      background: c(background, other.background),
      surface: c(surface, other.surface),
      surfaceAlt: c(surfaceAlt, other.surfaceAlt),
      border: c(border, other.border),
      ink: c(ink, other.ink),
      muted: c(muted, other.muted),
      accent: c(accent, other.accent),
      accentSoft: c(accentSoft, other.accentSoft),
      gold: c(gold, other.gold),
      success: c(success, other.success),
      mapGrid: c(mapGrid, other.mapGrid),
      mapAccess: c(mapAccess, other.mapAccess),
      mapAccessDash: c(mapAccessDash, other.mapAccessDash),
      mapTunnel: c(mapTunnel, other.mapTunnel),
    );
  }
}

extension StrataThemeData on ThemeData {
  StrataPalette get strata => extension<StrataPalette>() ?? StrataPalette.light;
}

ThemeData _build(Brightness brightness, StrataPalette p) {
  final scheme = ColorScheme(
    brightness: brightness,
    primary: p.accent,
    onPrimary: Colors.white,
    secondary: p.gold,
    onSecondary: p.ink,
    surface: p.surface,
    onSurface: p.ink,
    outline: p.border,
    error: const Color(0xFFB3261E),
    onError: Colors.white,
  );
  return ThemeData(
    useMaterial3: true,
    brightness: brightness,
    colorScheme: scheme,
    scaffoldBackgroundColor: p.background,
    fontFamily: 'Roboto',
    extensions: [p],
    appBarTheme: AppBarTheme(
      backgroundColor: Colors.transparent,
      foregroundColor: p.ink,
      elevation: 0,
      surfaceTintColor: Colors.transparent,
    ),
    dividerTheme: DividerThemeData(color: p.border, thickness: 1),
  );
}

ThemeData strataLightTheme() => _build(Brightness.light, StrataPalette.light);

ThemeData strataDarkTheme() => _build(Brightness.dark, StrataPalette.dark);

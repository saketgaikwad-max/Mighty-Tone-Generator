import 'package:flutter/material.dart';

class BossColors {
  // Surface — pedal enclosure
  static const surface = Color(0xFF3A3D42);
  static const surfaceLight = Color(0xFF454850);
  static const surfaceDark = Color(0xFF2E3035);
  static const surfaceDarker = Color(0xFF25272B);
  static const recess = Color(0xFF1A1C1F);

  // Enclosure gradient
  static const enclosureTop = Color(0xFF565D66);
  static const enclosureBottom = Color(0xFF2E3035);
  static const enclosureBorder = Color(0xFFA2AAB3);

  // LCD / Display
  static const lcd = Color(0xFF292D30);
  static const lcdDim = Color(0xFF484E53);
  static const lcdLit = Color(0xFFFFFFFF);
  static const segBg = Color(0xFF373B40);
  static const segLit = Color(0xFFEEF2F5);
  static const segGhost = Color(0xFF6A747C);

  // Track / Fader
  static const track = Color(0xFF373B40);
  static const trackGroove = Color(0xFF111622);

  // LED — Figma teal, not green
  static const led = Color(0xFF04FDBF);
  static const ledOff = Color(0xFF2C2D33);
  static const ledRed = Color(0xFFE74C3C);

  // LED-column meters
  static const meterYellow = Color(0xFFF39C12);
  static const meterRed = Color(0xFFE74C3C);
  static const meterOff = Color(0xFF374151);

  // Status (patch state pill, block borders)
  static const statusGreen = Color(0xFF2ECC71);
  static const blockSelected = Color(0xFF3498DB);
  static const blockInactive = Color(0xFF363A3F);

  // Chain block source tags
  static const sourceNam = Color(0xFF3498DB);
  static const sourceDsp = Color(0xFF9B59B6);
  static const sourceStock = Color(0xFF7F8C8D);

  // Decorative fader caps + translucent button fill
  static const faderCapTop = Color(0xFF8A9099);
  static const faderCapBottom = Color(0xFF5A6069);
  static const translucentButton = Color(0x33FFFFFF);

  // Signal chain connector strokes
  static const line = Color(0xFF7A8088);

  // Chrome / Metal
  static const chromeLight = Color(0xFFD8D8D8);
  static const chromeMid = Color(0xFFA0A0A0);
  static const chromeDark = Color(0xFF707070);
  static const faderHandle = Color(0xFFE8E8E8);

  // Text
  static const textPrimary = Color(0xFFFFFFFF);
  static const textSecondary = Color(0xFF9B9FA4);
  static const textDim = Color(0xFF5A5D62);
  static const label = Color(0xFF9A9DA2);

  // Glow
  static const glowBlue = Color(0xFF3388FF);

  // Boss button
  static const bossBtn = Color(0xFF454850);
  static const bossBtnBorder = Color(0xFF666A73);

  // Outline / border
  static const outline = Color(0xFF5F656E);
  static const subtleBorder = Color(0xFF50535A);

  // Tone bank colors — indexed list (kept for backward compat)
  static const bank = [
    Color(0xFF2ECC71), // 0 Green
    Color(0xFFE67E22), // 1 Orange
    Color(0xFFE74C3C), // 2 Red
    Color(0xFF3498DB), // 3 Blue
    Color(0xFF1ABC9C), // 4 Cyan
    Color(0xFFE91E8A), // 5 Pink
    Color(0xFF9B59B6), // 6 Lilac
  ];

  // Named bank colors — use these everywhere instead of hardcoded values
  static const bankGreen  = Color(0xFF2ECC71);
  static const bankOrange = Color(0xFFE67E22);
  static const bankRed    = Color(0xFFE74C3C);
  static const bankBlue   = Color(0xFF3498DB);
  static const bankCyan   = Color(0xFF1ABC9C);
  static const bankPink   = Color(0xFFE91E8A);
  static const bankPurple = Color(0xFF9B59B6);
  static const bankYellow = Color(0xFFE5C779); // comp/cab warm tone
  static const bankTeal   = Color(0xFF04FDBF); // same hue as led — PEQ / EQ

  // Signal chain block colors (from mighty-nam)
  // Keys match EffectSlotType case names (used via slotType.name lookups).
  // Legacy keys 'fxa', 'fxb', 'drive' are retained for string-literal
  // lookups in nam_capture_row.dart (NamGearType.pedal → 'drive').
  static const blockColors = {
    'gate':   Color(0xFF9AADC2), // Noise Gate — steel blue
    'comp':   Color(0xFFE5C779), // Compressor — warm yellow
    'fxa':    Color(0xFFF4AC75), // legacy FX-A key (kept for safety)
    'fxb':    Color(0xFFF4AC75), // legacy FX-B key (kept for safety)
    'drive':  Color(0xFFF4AC75), // legacy Drive key (used as literal in nam_capture_row)
    'nam':    Color(0xFF7BDDF3), // AMP / NAM — sky blue
    'cab':    Color(0xFF8AA6EE), // Cabinet — periwinkle
    'eq':     Color(0xFFA6D88A), // EQ — sage green
    'mod':    Color(0xFFC3A0EF), // Modulation — lavender
    'delay':  Color(0xFF7CE4BD), // Delay — seafoam
    'reverb': Color(0xFFEEA5C9), // Reverb — dusty pink
    // New EffectSlotType case names (after firmware-aligned rename):
    'wah':    Color(0xFFF4AC75), // WAH / Expression — warm orange
    'efx':    Color(0xFFF4AC75), // EFX — warm orange
    'sr':     Color(0xFF9AADC2), // Send/Return — steel blue (utility)
  };
}

class BossTheme {
  static ThemeData get dark => ThemeData(
    brightness: Brightness.dark,
    scaffoldBackgroundColor: const Color(0xFF242A2F),
    colorScheme: const ColorScheme.dark(
      surface: BossColors.surface,
      primary: BossColors.led,
      onPrimary: BossColors.textPrimary,
      secondary: BossColors.glowBlue,
      error: BossColors.ledRed,
    ),
    fontFamily: 'Archivo',
    textTheme: const TextTheme(
      titleLarge: TextStyle(
        fontSize: 19,
        fontWeight: FontWeight.w600,
        letterSpacing: 2.4,
        color: BossColors.textPrimary,
      ),
      titleMedium: TextStyle(
        fontSize: 17,
        fontWeight: FontWeight.w500,
        letterSpacing: 1.0,
        color: BossColors.textPrimary,
      ),
      bodyMedium: TextStyle(
        fontSize: 12,
        color: BossColors.textPrimary,
      ),
      labelSmall: TextStyle(
        fontSize: 9,
        fontWeight: FontWeight.w600,
        letterSpacing: 1.4,
        color: BossColors.textPrimary,
      ),
    ),
    appBarTheme: const AppBarTheme(
      backgroundColor: Colors.transparent,
      elevation: 0,
    ),
    useMaterial3: true,
  );
}

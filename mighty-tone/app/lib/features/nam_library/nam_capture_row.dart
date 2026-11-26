/// Reusable row widget for a single NamCapture.
///
/// Redesigned per DESIGN-SPEC-V1.md §4.2.3:
///   leading : dark square with per-category CustomPainter waveform icon
///   title   : capture name (12 px, Archivo)
///   subtitle: creator · gear type (9 px, dim)
///   trailing: LED (on-amp) | phone icon (on-phone) | ⋮ menu button
///
/// Supports multi-select mode via [inMultiSelect], [isSelected],
/// [onLongPress], and [onToggleSelect].
///
/// Backward-compatible with nam_browse_section.dart — all callbacks remain
/// optional.
library;

import 'dart:math' as math;

import 'package:flutter/material.dart';

import '../../core/models/nam_capture.dart';
import '../../core/theme/boss_theme.dart';
import '../../widgets/boss_led.dart';

// ─────────────────────────────────────────────────────────────────────────────
//  Row widget
// ─────────────────────────────────────────────────────────────────────────────

class NamCaptureRow extends StatelessWidget {
  const NamCaptureRow({
    super.key,
    required this.capture,
    // Actions (all optional — menu shows only non-null options)
    this.onDownload,
    this.onLoadToAmp,
    this.onRemoveFromAmp,
    this.onDelete,
    // Progress overlay
    this.showProgress = false,
    this.progress = 0.0,
    // Multi-select
    this.isSelected = false,
    this.inMultiSelect = false,
    this.onLongPress,
    this.onToggleSelect,
  });

  final NamCapture capture;

  /// Non-null when capture is not on device (shows DOWNLOAD in menu).
  final VoidCallback? onDownload;

  /// Non-null when on phone but not on amp (shows LOAD TO AMP in menu).
  final VoidCallback? onLoadToAmp;

  /// Non-null when loaded on amp (shows REMOVE FROM AMP in menu).
  final VoidCallback? onRemoveFromAmp;

  /// Delete from phone storage (shows REMOVE FROM PHONE in menu).
  final VoidCallback? onDelete;

  /// Show inline transfer progress bar.
  final bool showProgress;
  final double progress;

  /// Whether this row is checked in multi-select mode.
  final bool isSelected;

  /// Whether the list is currently in multi-select mode.
  final bool inMultiSelect;

  /// Called on long-press to enter multi-select mode.
  final VoidCallback? onLongPress;

  /// Called on tap while [inMultiSelect] is true.
  final VoidCallback? onToggleSelect;

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      behavior: HitTestBehavior.opaque,
      onLongPress: onLongPress,
      onTap: inMultiSelect ? onToggleSelect : null,
      child: Container(
        padding: const EdgeInsets.symmetric(vertical: 10),
        decoration: BoxDecoration(
          color: isSelected
              ? BossColors.led.withOpacity(0.07)
              : Colors.transparent,
          border: const Border(
            bottom: BorderSide(color: Color(0x40727A80), width: 1),
          ),
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Row(
              children: [
                // ── Selection circle (multi-select mode) ──
                if (inMultiSelect) ...[
                  _SelectCircle(isSelected: isSelected),
                  const SizedBox(width: 8),
                ],
                // ── Waveform leading icon ──
                _WaveformThumbnail(gearType: capture.gearType),
                const SizedBox(width: 10),
                // ── Name + subtitle ──
                Expanded(child: _MetaColumn(capture: capture)),
                const SizedBox(width: 6),
                // ── Trailing (LED + phone + menu) ──
                if (!inMultiSelect)
                  _TrailingActions(
                    capture: capture,
                    onDownload: onDownload,
                    onLoadToAmp: onLoadToAmp,
                    onRemoveFromAmp: onRemoveFromAmp,
                    onDelete: onDelete,
                  ),
              ],
            ),
            if (showProgress) ...[
              const SizedBox(height: 6),
              LinearProgressIndicator(
                value: progress,
                backgroundColor: BossColors.lcdDim,
                valueColor:
                    const AlwaysStoppedAnimation(BossColors.led),
                minHeight: 2,
              ),
            ],
          ],
        ),
      ),
    );
  }
}

// ─────────────────────────────────────────────────────────────────────────────
//  Selection circle
// ─────────────────────────────────────────────────────────────────────────────

class _SelectCircle extends StatelessWidget {
  const _SelectCircle({required this.isSelected});
  final bool isSelected;

  @override
  Widget build(BuildContext context) {
    return Container(
      width: 20,
      height: 20,
      decoration: BoxDecoration(
        shape: BoxShape.circle,
        color: isSelected ? BossColors.led : Colors.transparent,
        border: Border.all(
          color: isSelected ? BossColors.led : BossColors.textDim,
          width: 1.5,
        ),
      ),
      child: isSelected
          ? const Icon(Icons.check, size: 12, color: BossColors.recess)
          : null,
    );
  }
}

// ─────────────────────────────────────────────────────────────────────────────
//  Waveform thumbnail (CustomPainter — no SVG assets)
// ─────────────────────────────────────────────────────────────────────────────

/// 36 × 36 dark square with a per-category sine-wave icon drawn in
/// the block color for the gear type.  All amp-type captures get the same
/// waveform shape; per-category icon refinements are a later sprint.
class _WaveformThumbnail extends StatelessWidget {
  const _WaveformThumbnail({required this.gearType});
  final NamGearType gearType;

  @override
  Widget build(BuildContext context) {
    return Container(
      width: 36,
      height: 36,
      decoration: BoxDecoration(
        color: BossColors.recess,
        borderRadius: BorderRadius.circular(6),
        border:
            Border.all(color: BossColors.subtleBorder, width: 0.5),
      ),
      child: CustomPaint(
        painter: _WaveformPainter(gearType: gearType),
      ),
    );
  }
}

class _WaveformPainter extends CustomPainter {
  const _WaveformPainter({required this.gearType});
  final NamGearType gearType;

  /// Map gear type to the nearest block-color key.
  Color get _color => switch (gearType) {
        NamGearType.amp => BossColors.blockColors['nam']!,
        NamGearType.ampCab => BossColors.blockColors['cab']!,
        NamGearType.cab => BossColors.blockColors['cab']!,
        NamGearType.reverb => BossColors.blockColors['reverb']!,
        NamGearType.delay => BossColors.blockColors['delay']!,
        NamGearType.comp => BossColors.blockColors['comp']!,
        NamGearType.gate => BossColors.blockColors['gate']!,
        NamGearType.mod => BossColors.blockColors['mod']!,
        NamGearType.eq => BossColors.blockColors['eq']!,
        // drive / pedal / multi → warm-orange "drive" key
        _ => BossColors.blockColors['drive']!,
      };

  @override
  void paint(Canvas canvas, Size size) {
    final paint = Paint()
      ..color = _color.withOpacity(0.85)
      ..strokeWidth = 1.5
      ..style = PaintingStyle.stroke
      ..strokeCap = StrokeCap.round;

    final cx = size.width / 2;
    final cy = size.height / 2;
    final w = size.width * 0.70;
    final h = size.height * 0.28;

    final path = Path();
    const steps = 32;
    for (var i = 0; i <= steps; i++) {
      final t = i / steps;
      final x = cx - w / 2 + w * t;
      // 1.5 cycles gives a nicer sine wave that fits the square.
      final y = cy - math.sin(t * math.pi * 2 * 1.5) * h;
      if (i == 0) {
        path.moveTo(x, y);
      } else {
        path.lineTo(x, y);
      }
    }
    canvas.drawPath(path, paint);
  }

  @override
  bool shouldRepaint(covariant _WaveformPainter old) =>
      old.gearType != gearType;
}

// ─────────────────────────────────────────────────────────────────────────────
//  Meta column (name + subtitle)
// ─────────────────────────────────────────────────────────────────────────────

class _MetaColumn extends StatelessWidget {
  const _MetaColumn({required this.capture});
  final NamCapture capture;

  String get _subtitle {
    final parts = <String>[];
    if (capture.metadata.creatorName != null) {
      parts.add(capture.metadata.creatorName!);
    }
    parts.add(capture.gearType.shortLabel);
    return parts.join(' · ');
  }

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      mainAxisSize: MainAxisSize.min,
      children: [
        Text(
          capture.name,
          style: const TextStyle(
            fontSize: 12,
            fontWeight: FontWeight.w500,
            color: BossColors.textPrimary,
          ),
          overflow: TextOverflow.ellipsis,
          maxLines: 1,
        ),
        const SizedBox(height: 3),
        Text(
          _subtitle,
          style: const TextStyle(
            fontSize: 9,
            letterSpacing: 0.5,
            color: BossColors.textDim,
          ),
          overflow: TextOverflow.ellipsis,
          maxLines: 1,
        ),
      ],
    );
  }
}

// ─────────────────────────────────────────────────────────────────────────────
//  Trailing actions  (LED indicators + ⋮ menu)
// ─────────────────────────────────────────────────────────────────────────────

class _TrailingActions extends StatelessWidget {
  const _TrailingActions({
    required this.capture,
    this.onDownload,
    this.onLoadToAmp,
    this.onRemoveFromAmp,
    this.onDelete,
  });

  final NamCapture capture;
  final VoidCallback? onDownload;
  final VoidCallback? onLoadToAmp;
  final VoidCallback? onRemoveFromAmp;
  final VoidCallback? onDelete;

  @override
  Widget build(BuildContext context) {
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        // On-amp LED (teal)
        if (capture.isLoadedOnAmp)
          const Padding(
            padding: EdgeInsets.only(right: 5),
            child: BossLed(isOn: true, size: 7),
          ),
        // On-phone icon
        if (capture.isOnDevice && !capture.isLoadedOnAmp)
          const Padding(
            padding: EdgeInsets.only(right: 5),
            child: Icon(Icons.smartphone,
                size: 13, color: BossColors.textDim),
          ),
        // ⋮ menu
        GestureDetector(
          onTap: () => _showMenu(context),
          child: const Padding(
            padding: EdgeInsets.all(6),
            child: Icon(Icons.more_vert,
                size: 16, color: BossColors.textDim),
          ),
        ),
      ],
    );
  }

  void _showMenu(BuildContext context) {
    showModalBottomSheet<void>(
      context: context,
      backgroundColor: BossColors.surfaceDark,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(16)),
      ),
      builder: (ctx) => _ActionMenuSheet(
        captureName: capture.name,
        onDownload: onDownload != null
            ? () {
                Navigator.pop(ctx);
                onDownload!();
              }
            : null,
        onLoadToAmp: onLoadToAmp != null
            ? () {
                Navigator.pop(ctx);
                onLoadToAmp!();
              }
            : null,
        onRemoveFromAmp: onRemoveFromAmp != null
            ? () {
                Navigator.pop(ctx);
                onRemoveFromAmp!();
              }
            : null,
        onDelete: onDelete != null
            ? () {
                Navigator.pop(ctx);
                onDelete!();
              }
            : null,
      ),
    );
  }
}

// ─────────────────────────────────────────────────────────────────────────────
//  Action menu sheet
// ─────────────────────────────────────────────────────────────────────────────

class _ActionMenuSheet extends StatelessWidget {
  const _ActionMenuSheet({
    required this.captureName,
    this.onDownload,
    this.onLoadToAmp,
    this.onRemoveFromAmp,
    this.onDelete,
  });

  final String captureName;
  final VoidCallback? onDownload;
  final VoidCallback? onLoadToAmp;
  final VoidCallback? onRemoveFromAmp;
  final VoidCallback? onDelete;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 12),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          // ── Header ──
          Padding(
            padding: const EdgeInsets.fromLTRB(20, 4, 20, 8),
            child: Text(
              captureName,
              style: const TextStyle(
                fontSize: 13,
                fontWeight: FontWeight.w600,
                color: BossColors.textPrimary,
              ),
            ),
          ),
          const Divider(
              color: BossColors.subtleBorder, height: 1, thickness: 1),
          // ── Options ──
          if (onDownload != null)
            _MenuTile(
              icon: Icons.download_rounded,
              label: 'SAVE TO PHONE',
              color: BossColors.led,
              onTap: onDownload!,
            ),
          if (onLoadToAmp != null)
            _MenuTile(
              icon: Icons.amp_stories_outlined,
              label: 'LOAD TO AMP SLOT',
              color: BossColors.led,
              onTap: onLoadToAmp!,
            ),
          if (onRemoveFromAmp != null)
            _MenuTile(
              icon: Icons.eject_outlined,
              label: 'REMOVE FROM AMP',
              color: BossColors.textSecondary,
              onTap: onRemoveFromAmp!,
            ),
          if (onDelete != null)
            _MenuTile(
              icon: Icons.delete_outline,
              label: 'REMOVE FROM PHONE',
              color: BossColors.ledRed,
              onTap: onDelete!,
            ),
          // If no actions are available, show a placeholder.
          if (onDownload == null &&
              onLoadToAmp == null &&
              onRemoveFromAmp == null &&
              onDelete == null)
            const Padding(
              padding: EdgeInsets.all(20),
              child: Text(
                'NO ACTIONS AVAILABLE',
                textAlign: TextAlign.center,
                style: TextStyle(
                    fontSize: 9,
                    letterSpacing: 1.4,
                    color: BossColors.textDim),
              ),
            ),
        ],
      ),
    );
  }
}

class _MenuTile extends StatelessWidget {
  const _MenuTile({
    required this.icon,
    required this.label,
    required this.color,
    required this.onTap,
  });
  final IconData icon;
  final String label;
  final Color color;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return InkWell(
      onTap: onTap,
      child: Padding(
        padding:
            const EdgeInsets.symmetric(horizontal: 20, vertical: 14),
        child: Row(
          children: [
            Icon(icon, size: 16, color: color),
            const SizedBox(width: 12),
            Text(
              label,
              style: TextStyle(
                fontSize: 11,
                letterSpacing: 1.0,
                fontWeight: FontWeight.w600,
                color: color,
              ),
            ),
          ],
        ),
      ),
    );
  }
}

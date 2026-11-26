import 'dart:math' as math;

import 'package:flutter/material.dart';

import '../core/models/chain.dart';
import '../core/models/effect.dart';
import '../core/models/nam_capture.dart';
import '../core/models/peq_model.dart';
import '../core/theme/boss_theme.dart';
import 'boss_led.dart';

// ---------------------------------------------------------------------------
// ChainBlockCard
// ---------------------------------------------------------------------------

/// Signal chain block card — the core visual unit of the chain strip.
///
/// Three modes, each via a named constructor:
///
/// * [ChainBlockCard.fromSlot] — standard NAM capture slot
/// * [ChainBlockCard.peqSlot]  — firmware PEQ (no capture)
/// * [ChainBlockCard.empty]    — dashed "add capture" placeholder
class ChainBlockCard extends StatelessWidget {
  // Internal discriminator
  final _CardMode _mode;

  final ChainSlot? _slot;
  final ParametricEQ? _peq;

  final bool isSelected;
  final VoidCallback? onTap;
  final VoidCallback? onLongPress;
  final bool showDragHandle;

  /// When true **and** the slot is bypassed, renders an 'IN NAM' badge
  /// instead of the plain grayscale bypass tint, signalling that the cab IR
  /// is already included in the loaded amp+cab NAM capture.
  ///
  /// Only meaningful for the cab slot; defaults to false everywhere else.
  final bool isAmpCabActive;

  /// When non-null, the slot has a custom DaisySP algorithm assigned.
  ///
  /// A small teal 'DSP' badge is shown in the top-right corner of the block,
  /// and [dspAlgoName] replaces the stock slot-type name in the label area
  /// (e.g. 'TREMOLO' instead of 'MODULATION').
  final String? dspAlgoName;

  // ---- Named constructors ------------------------------------------------

  /// Standard capture slot driven by [slot].
  const ChainBlockCard.fromSlot({
    super.key,
    required ChainSlot slot,
    required this.isSelected,
    this.onTap,
    this.onLongPress,
    this.showDragHandle = false,
    this.isAmpCabActive = false,
    this.dspAlgoName,
  })  : _mode = _CardMode.slot,
        _slot = slot,
        _peq = null;

  /// Firmware PEQ slot — always present, no NAM capture.
  const ChainBlockCard.peqSlot({
    super.key,
    required ParametricEQ peq,
    this.isSelected = false,
    this.onTap,
  })  : _mode = _CardMode.peq,
        _slot = null,
        _peq = peq,
        isAmpCabActive = false,
        onLongPress = null,
        dspAlgoName = null,
        showDragHandle = false;

  /// Empty / add-capture placeholder.
  const ChainBlockCard.empty({
    super.key,
    this.onTap,
    this.onLongPress,
  })  : _mode = _CardMode.empty,
        _slot = null,
        _peq = null,
        isSelected = false,
        isAmpCabActive = false,
        dspAlgoName = null,
        showDragHandle = false;

  // ---- Build -------------------------------------------------------------

  @override
  Widget build(BuildContext context) {
    final pad = _PadRecess(
      isSelected: isSelected,
      child: switch (_mode) {
        _CardMode.empty => const _EmptyPad(),
        _CardMode.peq   => _PeqPad(peq: _peq!, isSelected: isSelected),
        _CardMode.slot  => _SlotPad(
          slot: _slot!,
          isSelected: isSelected,
          isAmpCabActive: isAmpCabActive,
          dspAlgoName: dspAlgoName,
        ),
      },
    );

    // When a custom DaisySP algo is assigned, overlay a small teal 'DSP' badge
    // in the top-right corner of the pad (Clip.none allows slight overflow).
    final paddedPad = dspAlgoName != null
        ? Stack(
            clipBehavior: Clip.none,
            children: [
              pad,
              Positioned(
                top: -3,
                right: -3,
                child: Container(
                  padding: const EdgeInsets.symmetric(horizontal: 3, vertical: 1),
                  decoration: BoxDecoration(
                    color: BossColors.led,
                    borderRadius: BorderRadius.circular(3),
                    boxShadow: [
                      BoxShadow(
                        color: BossColors.led.withOpacity(0.55),
                        blurRadius: 5,
                      ),
                    ],
                  ),
                  child: const Text(
                    'DSP',
                    style: TextStyle(
                      fontSize: 5,
                      fontWeight: FontWeight.w700,
                      letterSpacing: 0.3,
                      color: BossColors.recess,
                    ),
                  ),
                ),
              ),
            ],
          )
        : pad;

    return GestureDetector(
      onTap: onTap,
      onLongPress: onLongPress,
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          paddedPad,
          if (showDragHandle) _DragHandle(),
        ],
      ),
    );
  }
}

enum _CardMode { slot, peq, empty }

// ---------------------------------------------------------------------------
// Outer recess container (shared by all modes)
// ---------------------------------------------------------------------------

class _PadRecess extends StatelessWidget {
  const _PadRecess({required this.isSelected, required this.child});

  final bool isSelected;
  final Widget child;

  @override
  Widget build(BuildContext context) {
    return Container(
      width: 64,
      height: 72,
      padding: const EdgeInsets.all(3),
      decoration: BoxDecoration(
        color: BossColors.recess,
        border: Border.all(
          color: const Color(0xFF363A3F),
          width: 2,
        ),
        borderRadius: BorderRadius.circular(14),
        boxShadow: const [
          BoxShadow(
            color: Color(0xFF191C22),
            offset: Offset(-2, 2),
            blurRadius: 2,
            blurStyle: BlurStyle.inner,
          ),
          BoxShadow(
            color: Color(0xFF191C22),
            offset: Offset(2, -2),
            blurRadius: 2,
            blurStyle: BlurStyle.inner,
          ),
          BoxShadow(
            color: Color(0xFF191C22),
            offset: Offset(-2, -2),
            blurRadius: 2,
            blurStyle: BlurStyle.inner,
          ),
          BoxShadow(
            color: Color(0xFF191C22),
            offset: Offset(2, 2),
            blurRadius: 2,
            blurStyle: BlurStyle.inner,
          ),
        ],
      ),
      child: child,
    );
  }
}

// ---------------------------------------------------------------------------
// Empty / add-capture pad
// ---------------------------------------------------------------------------

class _EmptyPad extends StatelessWidget {
  const _EmptyPad();

  @override
  Widget build(BuildContext context) {
    // Dark recess background + dashed border (opacity 0.4)
    return Container(
      decoration: BoxDecoration(
        color: BossColors.surfaceDarker,
        borderRadius: BorderRadius.circular(11),
      ),
      child: CustomPaint(
        painter: _DashedBorderPainter(
          color: BossColors.outline.withOpacity(0.4),
          borderRadius: 11,
          dashWidth: 5,
          dashSpace: 4,
        ),
        child: Center(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Icon(
                Icons.add,
                size: 20,
                color: BossColors.textPrimary.withOpacity(0.5),
              ),
              const SizedBox(height: 2),
              Text(
                'TAP TO\nADD',
                textAlign: TextAlign.center,
                style: TextStyle(
                  fontSize: 7,
                  letterSpacing: 0.8,
                  height: 1.3,
                  color: BossColors.textPrimary.withOpacity(0.5),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

// ---------------------------------------------------------------------------
// PEQ slot pad
// ---------------------------------------------------------------------------

class _PeqPad extends StatelessWidget {
  const _PeqPad({required this.peq, required this.isSelected});

  final ParametricEQ peq;
  final bool isSelected;

  @override
  Widget build(BuildContext context) {
    final isActive = peq.enabled;
    return AnimatedContainer(
      duration: const Duration(milliseconds: 150),
      decoration: BoxDecoration(
        borderRadius: BorderRadius.circular(11),
        gradient: const LinearGradient(
          begin: Alignment.topCenter,
          end: Alignment.bottomCenter,
          colors: [Color(0xFF5A6269), Color(0xFF4C5158)],
        ),
        border: Border.all(
          color: isSelected ? BossColors.glowBlue : const Color(0xFF8C8F97),
          width: 2,
        ),
        boxShadow: isSelected
            ? [
                BoxShadow(
                  color: BossColors.glowBlue.withOpacity(0.55),
                  blurRadius: 12,
                ),
              ]
            : const [],
      ),
      child: Padding(
        padding: const EdgeInsets.fromLTRB(3, 4, 3, 4),
        child: Column(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [
            // Top row: LED
            Align(
              alignment: Alignment.topRight,
              child: Padding(
                padding: const EdgeInsets.only(right: 1),
                child: BossLed(isOn: isActive, size: 6),
              ),
            ),
            // Mini 4-band EQ curve preview
            SizedBox(
              width: 40,
              height: 22,
              child: CustomPaint(
                painter: _PeqCurvePainter(peq: peq),
              ),
            ),
            // Label
            Text(
              'PARAM EQ',
              style: TextStyle(
                fontSize: 6.5,
                letterSpacing: 0.8,
                color: isActive
                    ? BossColors.bankTeal
                    : BossColors.textDim,
              ),
              textAlign: TextAlign.center,
            ),
          ],
        ),
      ),
    );
  }
}

// ---------------------------------------------------------------------------
// Standard capture slot pad
// ---------------------------------------------------------------------------

class _SlotPad extends StatelessWidget {
  const _SlotPad({
    required this.slot,
    required this.isSelected,
    this.isAmpCabActive = false,
    this.dspAlgoName,
  });

  final ChainSlot slot;
  final bool isSelected;

  /// When true and the slot is bypassed, an 'IN NAM' overlay badge is shown
  /// to communicate that the cabinet is already included in the loaded amp+cab
  /// NAM capture rather than being manually bypassed.
  final bool isAmpCabActive;

  /// When non-null, displayed in place of the stock slot-type name in the
  /// label area (e.g. 'TREMOLO' instead of 'GATE').
  final String? dspAlgoName;

  @override
  Widget build(BuildContext context) {
    final capture = slot.loadedCapture;
    final isActive = slot.enabled && capture != null;
    final showInNamBadge = isAmpCabActive && !slot.enabled;

    final card = AnimatedContainer(
      duration: const Duration(milliseconds: 150),
      decoration: BoxDecoration(
        borderRadius: BorderRadius.circular(11),
        gradient: const LinearGradient(
          begin: Alignment.topCenter,
          end: Alignment.bottomCenter,
          colors: [Color(0xFF5A6269), Color(0xFF4C5158)],
        ),
        border: Border.all(
          color: isSelected ? BossColors.glowBlue : const Color(0xFF8C8F97),
          width: 2,
        ),
        boxShadow: isSelected
            ? [
                BoxShadow(
                  color: BossColors.glowBlue.withOpacity(0.55),
                  blurRadius: 12,
                ),
              ]
            : const [],
      ),
      child: Padding(
        padding: const EdgeInsets.fromLTRB(3, 4, 3, 4),
        child: ColorFiltered(
          colorFilter: (slot.isNotEmpty && !slot.enabled)
              ? const ColorFilter.matrix(<double>[
                  0.2126, 0.7152, 0.0722, 0, 0,
                  0.2126, 0.7152, 0.0722, 0, 0,
                  0.2126, 0.7152, 0.0722, 0, 0,
                  0,      0,      0,      0.4, 0,
                ])
              : const ColorFilter.mode(
                  Colors.transparent,
                  BlendMode.dst,
                ),
          child: Column(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              // Top row: gear-type badge (left) + LED (right)
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  if (capture != null)
                    _GearTypeBadge(gearType: capture.gearType)
                  else
                    _SlotTypeBadge(slotType: slot.slotType),
                  Padding(
                    padding: const EdgeInsets.only(right: 1),
                    child: BossLed(isOn: isActive, size: 6),
                  ),
                ],
              ),
              // Thumbnail or icon face
              _ThumbnailFace(
                slot: slot,
                capture: capture,
              ),
              // Capture name + creator (or DSP algo name override)
              _CaptureLabel(capture: capture, slot: slot, dspAlgoName: dspAlgoName),
            ],
          ),
        ),
      ),
    );

    // For a standard bypass just return the (already greyed-out) card.
    if (!showInNamBadge) return card;

    // Amp+cab auto-bypass: overlay an 'IN NAM' teal badge so the user knows
    // the cabinet is already included in the NAM capture, not manually off.
    return Stack(
      children: [
        card,
        Positioned.fill(
          child: Container(
            decoration: BoxDecoration(
              borderRadius: BorderRadius.circular(11),
              color: BossColors.bankTeal.withOpacity(0.12),
              border: Border.all(
                color: BossColors.bankTeal.withOpacity(0.5),
                width: 1,
              ),
            ),
            child: const Center(
              child: Text(
                'IN NAM',
                style: TextStyle(
                  fontSize: 7,
                  letterSpacing: 0.9,
                  fontWeight: FontWeight.w700,
                  color: BossColors.bankTeal,
                ),
                textAlign: TextAlign.center,
              ),
            ),
          ),
        ),
      ],
    );
  }
}

// ---------------------------------------------------------------------------
// Sub-widgets for slot pad
// ---------------------------------------------------------------------------

/// Colored pill badge showing the NAM gear type (e.g. 'AMP', 'DRIVE').
class _GearTypeBadge extends StatelessWidget {
  const _GearTypeBadge({required this.gearType});
  final NamGearType gearType;

  Color get _badgeColor => switch (gearType) {
        NamGearType.amp    => BossColors.bankOrange,
        NamGearType.ampCab => BossColors.bankOrange,
        NamGearType.cab    => BossColors.bankYellow,
        NamGearType.drive  => BossColors.bankRed,
        NamGearType.comp   => BossColors.bankBlue,
        NamGearType.gate   => BossColors.bankGreen,
        NamGearType.mod    => BossColors.bankPurple,
        NamGearType.delay  => BossColors.bankPurple,
        NamGearType.reverb => BossColors.bankPurple,
        NamGearType.eq     => BossColors.bankTeal,
        _                  => BossColors.textSecondary,
      };

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 3, vertical: 1),
      decoration: BoxDecoration(
        color: _badgeColor.withOpacity(0.22),
        border: Border.all(color: _badgeColor.withOpacity(0.7), width: 0.8),
        borderRadius: BorderRadius.circular(3),
      ),
      child: Text(
        gearType.shortLabel,
        style: TextStyle(
          fontSize: 5,
          letterSpacing: 0.5,
          fontWeight: FontWeight.w700,
          color: _badgeColor,
        ),
      ),
    );
  }
}

/// Slot type badge for empty slots (shows the slot name, not gear type).
class _SlotTypeBadge extends StatelessWidget {
  const _SlotTypeBadge({required this.slotType});
  final EffectSlotType slotType;

  Color get _color =>
      BossColors.blockColors[slotType.name] ?? BossColors.textDim;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 3, vertical: 1),
      decoration: BoxDecoration(
        color: _color.withOpacity(0.12),
        border: Border.all(color: _color.withOpacity(0.4), width: 0.8),
        borderRadius: BorderRadius.circular(3),
      ),
      child: Text(
        slotType.shortName,
        style: TextStyle(
          fontSize: 5,
          letterSpacing: 0.5,
          fontWeight: FontWeight.w700,
          color: _color.withOpacity(0.7),
        ),
      ),
    );
  }
}

class _ThumbnailFace extends StatelessWidget {
  const _ThumbnailFace({required this.slot, required this.capture});

  final ChainSlot slot;
  final NamCapture? capture;

  Color get _slotColor =>
      BossColors.blockColors[slot.slotType.name] ?? BossColors.textSecondary;

  @override
  Widget build(BuildContext context) {
    final imageUrl = capture?.metadata.imageUrl;
    return Container(
      width: 40,
      height: 22,
      decoration: BoxDecoration(
        color: const Color(0xFF1A1E22),
        borderRadius: BorderRadius.circular(4),
        boxShadow: const [
          BoxShadow(
            color: Color(0x99000000),
            offset: Offset(0, 1),
            blurRadius: 3,
            blurStyle: BlurStyle.inner,
          ),
        ],
      ),
      clipBehavior: Clip.antiAlias,
      child: imageUrl != null
          ? Image.network(
              imageUrl,
              fit: BoxFit.cover,
              errorBuilder: (_, __, ___) =>
                  _IconFace(color: _slotColor, slotType: slot.slotType),
            )
          : _IconFace(color: _slotColor, slotType: slot.slotType),
    );
  }
}

class _IconFace extends StatelessWidget {
  const _IconFace({required this.color, required this.slotType});
  final Color color;
  final EffectSlotType slotType;

  @override
  Widget build(BuildContext context) {
    return CustomPaint(
      painter: _painterFor(slotType, color.withOpacity(0.65)),
    );
  }

  static CustomPainter _painterFor(EffectSlotType type, Color color) {
    return switch (type) {
      EffectSlotType.nam    => _NamIconPainter(color: color),
      EffectSlotType.cab    => _CabIconPainter(color: color),
      EffectSlotType.eq     => _EqIconPainter(color: color),
      EffectSlotType.reverb => _ReverbIconPainter(color: color),
      EffectSlotType.delay  => _DelayIconPainter(color: color),
      EffectSlotType.comp   => _CompIconPainter(color: color),
      EffectSlotType.gate   => _GateIconPainter(color: color),
      EffectSlotType.mod    => _ModIconPainter(color: color),
      _                     => _DefaultBlockIconPainter(color: color),
    };
  }
}

class _CaptureLabel extends StatelessWidget {
  const _CaptureLabel({
    required this.capture,
    required this.slot,
    this.dspAlgoName,
  });

  final NamCapture? capture;
  final ChainSlot slot;

  /// When non-null and there is no capture loaded, displays this string
  /// (the DaisySP algo name) instead of the firmware slot-type label.
  final String? dspAlgoName;

  @override
  Widget build(BuildContext context) {
    if (capture == null) {
      // Show DSP algo name when assigned, otherwise the slot-type name.
      final label = dspAlgoName ?? slot.slotType.displayName;
      return Text(
        label.toUpperCase(),
        style: TextStyle(
          fontSize: 6.5,
          letterSpacing: 0.6,
          color: dspAlgoName != null ? BossColors.led : BossColors.textDim,
        ),
        textAlign: TextAlign.center,
        overflow: TextOverflow.ellipsis,
      );
    }
    return Column(
      children: [
        Text(
          capture!.name,
          style: const TextStyle(
            fontSize: 6.5,
            letterSpacing: 0.5,
            color: BossColors.textPrimary,
          ),
          textAlign: TextAlign.center,
          overflow: TextOverflow.ellipsis,
          maxLines: 1,
        ),
        if (capture!.metadata.creatorName != null)
          Text(
            capture!.metadata.creatorName!,
            style: const TextStyle(
              fontSize: 5.5,
              color: BossColors.textDim,
            ),
            textAlign: TextAlign.center,
            overflow: TextOverflow.ellipsis,
            maxLines: 1,
          ),
      ],
    );
  }
}

class _DragHandle extends StatelessWidget {
  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(top: 2),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: List.generate(
          3,
          (_) => Container(
            width: 3,
            height: 3,
            margin: const EdgeInsets.symmetric(horizontal: 1),
            decoration: BoxDecoration(
              shape: BoxShape.circle,
              color: BossColors.textDim.withOpacity(0.5),
            ),
          ),
        ),
      ),
    );
  }
}

// ---------------------------------------------------------------------------
// Custom painters
// ---------------------------------------------------------------------------

/// Mini 4-band EQ curve for the PEQ slot card.
class _PeqCurvePainter extends CustomPainter {
  const _PeqCurvePainter({required this.peq});
  final ParametricEQ peq;

  @override
  void paint(Canvas canvas, Size size) {
    final paint = Paint()
      ..color = BossColors.bankTeal.withOpacity(0.85)
      ..strokeWidth = 1.3
      ..style = PaintingStyle.stroke
      ..strokeCap = StrokeCap.round;

    final baseLine = size.height / 2;

    // Draw a simple polyline through band gain positions.
    // X-axis: log-scale across 20–20000 Hz, clamped to widget width.
    final points = <Offset>[];
    points.add(Offset(0, baseLine)); // start flat

    for (final band in peq.bands) {
      if (!band.enabled) continue;
      final xFrac = (math.log(band.centerFreqHz / 20) /
              math.log(20000 / 20))
          .clamp(0.0, 1.0);
      final x = xFrac * size.width;
      final gainFrac = band.gainDb / 18.0; // -1..+1
      final y = baseLine - gainFrac * (size.height / 2 - 2);
      points.add(Offset(x, y));
    }

    points.add(Offset(size.width, baseLine)); // end flat

    if (points.length >= 2) {
      final path = Path()..moveTo(points.first.dx, points.first.dy);
      for (var i = 1; i < points.length; i++) {
        path.lineTo(points[i].dx, points[i].dy);
      }
      canvas.drawPath(path, paint);
    }

    // Centre reference line (dim)
    final refPaint = Paint()
      ..color = BossColors.textDim.withOpacity(0.3)
      ..strokeWidth = 0.7;
    canvas.drawLine(
      Offset(0, baseLine),
      Offset(size.width, baseLine),
      refPaint,
    );
  }

  @override
  bool shouldRepaint(covariant _PeqCurvePainter old) => old.peq != peq;
}

/// Dashed rounded-rectangle border painter.
class _DashedBorderPainter extends CustomPainter {
  const _DashedBorderPainter({
    required this.color,
    required this.borderRadius,
    required this.dashWidth,
    required this.dashSpace,
  });

  final Color color;
  final double borderRadius;
  final double dashWidth;
  final double dashSpace;

  @override
  void paint(Canvas canvas, Size size) {
    final paint = Paint()
      ..color = color
      ..style = PaintingStyle.stroke
      ..strokeWidth = 1.5;

    final path = Path()
      ..addRRect(RRect.fromRectAndRadius(
        Offset.zero & size,
        Radius.circular(borderRadius),
      ));

    final metrics = path.computeMetrics().first;
    double distance = 0;
    while (distance < metrics.length) {
      final end = (distance + dashWidth).clamp(0.0, metrics.length);
      canvas.drawPath(metrics.extractPath(distance, end), paint);
      distance += dashWidth + dashSpace;
    }
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => false;
}

/// Default block icon — simple parallel bars in the slot color.
class _DefaultBlockIconPainter extends CustomPainter {
  const _DefaultBlockIconPainter({required this.color});
  final Color color;

  @override
  void paint(Canvas canvas, Size size) {
    final paint = Paint()
      ..color = color
      ..strokeWidth = 1.3
      ..strokeCap = StrokeCap.round;

    final cx = size.width / 2;
    final cy = size.height / 2;
    for (final dx in [-7.0, 0.0, 7.0]) {
      final h = dx == 0 ? 12.0 : 8.0;
      canvas.drawLine(
        Offset(cx + dx, cy - h / 2),
        Offset(cx + dx, cy + h / 2),
        paint,
      );
    }
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => false;
}

// ---------------------------------------------------------------------------
// Per-category block icons (Sprint 2)
// All canvases: 40 × 22 px (from _ThumbnailFace dimensions)
// ---------------------------------------------------------------------------

/// NAM / AMP — sine-wave waveform shape.
class _NamIconPainter extends CustomPainter {
  const _NamIconPainter({required this.color});
  final Color color;

  @override
  void paint(Canvas canvas, Size size) {
    final paint = Paint()
      ..color = color
      ..strokeWidth = 1.5
      ..style = PaintingStyle.stroke
      ..strokeCap = StrokeCap.round;

    const steps = 60;
    final path = Path();
    for (var i = 0; i <= steps; i++) {
      final t = i / steps;
      final x = t * size.width;
      final y = size.height / 2 -
          math.sin(t * 2 * math.pi) * (size.height / 2 - 3);
      if (i == 0) {
        path.moveTo(x, y);
      } else {
        path.lineTo(x, y);
      }
    }
    canvas.drawPath(path, paint);
  }

  @override
  bool shouldRepaint(covariant _NamIconPainter old) => old.color != color;
}

/// CAB — speaker cone (outer ring + inner cone + dust cap dot).
class _CabIconPainter extends CustomPainter {
  const _CabIconPainter({required this.color});
  final Color color;

  @override
  void paint(Canvas canvas, Size size) {
    final paint = Paint()
      ..color = color
      ..strokeWidth = 1.3
      ..style = PaintingStyle.stroke;

    final cx = size.width / 2;
    final cy = size.height / 2;
    final r1 = size.height / 2 - 1.5;
    final r2 = r1 * 0.6;
    final r3 = r1 * 0.3;

    canvas.drawCircle(Offset(cx, cy), r1, paint);
    canvas.drawCircle(Offset(cx, cy), r2, paint);
    // Dust cap (filled)
    canvas.drawCircle(
      Offset(cx, cy),
      r3,
      Paint()..color = color,
    );
  }

  @override
  bool shouldRepaint(covariant _CabIconPainter old) => old.color != color;
}

/// EQ — stylised frequency-response curve (3 peaks).
class _EqIconPainter extends CustomPainter {
  const _EqIconPainter({required this.color});
  final Color color;

  @override
  void paint(Canvas canvas, Size size) {
    final paint = Paint()
      ..color = color
      ..strokeWidth = 1.4
      ..style = PaintingStyle.stroke
      ..strokeCap = StrokeCap.round;

    final cy = size.height / 2;
    final w = size.width;
    final h = size.height;

    // Baseline
    final refPaint = Paint()
      ..color = color.withOpacity(0.3)
      ..strokeWidth = 0.7;
    canvas.drawLine(Offset(0, cy), Offset(w, cy), refPaint);

    // Three dy offsets: low-boost, mid-scoop, high-boost
    final dy0 = -(h * 0.35);  // low shelf boost  (x=0.15)
    final dy1 =  (h * 0.28);  // mid scoop        (x=0.50)
    final dy2 = -(h * 0.32);  // high boost       (x=0.82)

    final path = Path()..moveTo(0, cy);
    path.cubicTo(w * 0.05, cy, w * 0.08, cy + dy0, w * 0.15, cy + dy0);
    path.cubicTo(w * 0.22, cy + dy0, w * 0.30, cy, w * 0.38, cy);
    path.cubicTo(w * 0.44, cy, w * 0.47, cy + dy1, w * 0.50, cy + dy1);
    path.cubicTo(w * 0.53, cy + dy1, w * 0.56, cy, w * 0.65, cy);
    path.cubicTo(w * 0.73, cy, w * 0.77, cy + dy2, w * 0.82, cy + dy2);
    path.cubicTo(w * 0.87, cy + dy2, w * 0.93, cy, w, cy);
    canvas.drawPath(path, paint);
  }

  @override
  bool shouldRepaint(covariant _EqIconPainter old) => old.color != color;
}

/// REVERB — concentric arcs spreading outward (decay fan).
class _ReverbIconPainter extends CustomPainter {
  const _ReverbIconPainter({required this.color});
  final Color color;

  @override
  void paint(Canvas canvas, Size size) {
    const arcCount = 4;
    final cx = size.width * 0.3;
    final cy = size.height / 2;

    for (var i = 1; i <= arcCount; i++) {
      final r = (size.height * 0.18) + i * (size.height * 0.14);
      final alpha = (1.0 - i / (arcCount + 1));
      final paint = Paint()
        ..color = color.withOpacity(alpha)
        ..strokeWidth = 1.0
        ..style = PaintingStyle.stroke;
      canvas.drawArc(
        Rect.fromCircle(center: Offset(cx, cy), radius: r),
        -math.pi * 0.55,
        math.pi * 1.1,
        false,
        paint,
      );
    }
  }

  @override
  bool shouldRepaint(covariant _ReverbIconPainter old) => old.color != color;
}

/// DELAY — echo dots with decreasing size, on a timing line.
class _DelayIconPainter extends CustomPainter {
  const _DelayIconPainter({required this.color});
  final Color color;

  @override
  void paint(Canvas canvas, Size size) {
    final linePaint = Paint()
      ..color = color.withOpacity(0.35)
      ..strokeWidth = 0.8;

    final cy = size.height / 2;
    canvas.drawLine(Offset(4, cy), Offset(size.width - 4, cy), linePaint);

    const dots = 4;
    final spacing = (size.width - 10) / (dots - 1);
    for (var i = 0; i < dots; i++) {
      final x = 5.0 + i * spacing;
      final r = 3.5 - i * 0.6; // shrinking
      final alpha = 1.0 - i * 0.22;
      canvas.drawCircle(
        Offset(x, cy),
        r,
        Paint()..color = color.withOpacity(alpha),
      );
    }
  }

  @override
  bool shouldRepaint(covariant _DelayIconPainter old) => old.color != color;
}

/// COMP — dynamic range compression bar graph + knee line.
class _CompIconPainter extends CustomPainter {
  const _CompIconPainter({required this.color});
  final Color color;

  @override
  void paint(Canvas canvas, Size size) {
    final bottom = size.height - 2.0;
    const bars = 5;
    final spacing = size.width / (bars + 1);

    // Input bars (full height)
    final inputHeights = [0.4, 0.55, 0.7, 0.85, 1.0];
    // Output bars (compressed — same as input below knee, reduced above)
    final outputHeights = [0.4, 0.52, 0.60, 0.68, 0.74];

    for (var i = 0; i < bars; i++) {
      final x = spacing * (i + 1);
      // Ghost (input height)
      canvas.drawLine(
        Offset(x, bottom),
        Offset(x, bottom - inputHeights[i] * (size.height - 4)),
        Paint()
          ..color = color.withOpacity(0.22)
          ..strokeWidth = 4.0
          ..strokeCap = StrokeCap.round,
      );
      // Actual (compressed output)
      canvas.drawLine(
        Offset(x, bottom),
        Offset(x, bottom - outputHeights[i] * (size.height - 4)),
        Paint()
          ..color = color.withOpacity(0.85)
          ..strokeWidth = 3.5
          ..strokeCap = StrokeCap.round,
      );
    }

    // Knee line
    final kneePaint = Paint()
      ..color = color.withOpacity(0.55)
      ..strokeWidth = 0.8
      ..style = PaintingStyle.stroke;
    final kneePath = Path()
      ..moveTo(2, bottom - 0.4 * (size.height - 4))
      ..lineTo(size.width * 0.5, bottom - 0.65 * (size.height - 4))
      ..lineTo(size.width - 2, bottom - 0.74 * (size.height - 4));
    canvas.drawPath(kneePath, kneePaint);
  }

  @override
  bool shouldRepaint(covariant _CompIconPainter old) => old.color != color;
}

/// GATE — two opposing chevrons (< >) representing open/closed gate.
class _GateIconPainter extends CustomPainter {
  const _GateIconPainter({required this.color});
  final Color color;

  @override
  void paint(Canvas canvas, Size size) {
    final paint = Paint()
      ..color = color
      ..strokeWidth = 1.5
      ..style = PaintingStyle.stroke
      ..strokeJoin = StrokeJoin.round
      ..strokeCap = StrokeCap.round;

    final cx = size.width / 2;
    final cy = size.height / 2;
    const spread = 7.0;
    const chevH = 5.5;

    // Left chevron <
    final leftPath = Path()
      ..moveTo(cx - spread + chevH, cy - chevH)
      ..lineTo(cx - spread, cy)
      ..lineTo(cx - spread + chevH, cy + chevH);
    canvas.drawPath(leftPath, paint);

    // Right chevron >
    final rightPath = Path()
      ..moveTo(cx + spread - chevH, cy - chevH)
      ..lineTo(cx + spread, cy)
      ..lineTo(cx + spread - chevH, cy + chevH);
    canvas.drawPath(rightPath, paint);
  }

  @override
  bool shouldRepaint(covariant _GateIconPainter old) => old.color != color;
}

/// MOD — two interlocking sine waves (modulation / chorus/phaser).
class _ModIconPainter extends CustomPainter {
  const _ModIconPainter({required this.color});
  final Color color;

  @override
  void paint(Canvas canvas, Size size) {
    final paint1 = Paint()
      ..color = color
      ..strokeWidth = 1.3
      ..style = PaintingStyle.stroke
      ..strokeCap = StrokeCap.round;

    final paint2 = Paint()
      ..color = color.withOpacity(0.45)
      ..strokeWidth = 1.3
      ..style = PaintingStyle.stroke
      ..strokeCap = StrokeCap.round;

    const steps = 50;
    final path1 = Path();
    final path2 = Path();
    for (var i = 0; i <= steps; i++) {
      final t = i / steps;
      final x = t * size.width;
      final y1 = size.height / 2 -
          math.sin(t * 2 * math.pi) * (size.height / 2 - 3);
      final y2 = size.height / 2 -
          math.sin(t * 2 * math.pi + math.pi * 0.5) * (size.height / 2 - 3);
      if (i == 0) {
        path1.moveTo(x, y1);
        path2.moveTo(x, y2);
      } else {
        path1.lineTo(x, y1);
        path2.lineTo(x, y2);
      }
    }
    canvas.drawPath(path1, paint1);
    canvas.drawPath(path2, paint2);
  }

  @override
  bool shouldRepaint(covariant _ModIconPainter old) => old.color != color;
}

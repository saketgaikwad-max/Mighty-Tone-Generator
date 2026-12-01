import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../core/models/chain.dart';
import '../core/models/effect.dart';
import '../core/models/nam_capture.dart';
import '../core/models/peq_model.dart';
import '../core/theme/boss_theme.dart';
import 'boss_led.dart';

// ---------------------------------------------------------------------------
// ChainBlockCard
// ---------------------------------------------------------------------------

/// Signal chain block card (56 × 64) — the core visual unit of the chain.
///
/// Three modes, each via a named constructor:
///
/// * [ChainBlockCard.fromSlot] — firmware node, optionally with a capture
/// * [ChainBlockCard.peqSlot]  — firmware PEQ (no capture)
/// * [ChainBlockCard.empty]    — dashed "add capture" placeholder
///
/// Slot and PEQ cards show a type badge (top-left), a NAM/DSP/STK source tag
/// (top-right), a 24 × 24 icon with an LED, and the block name.
///
/// ## Swipe-to-toggle gesture (slot and PEQ cards only)
/// Long-press the card to arm it (subtle white pulse + medium haptic), then
/// drag up (≥ 20 dp) to bypass or down (≥ 20 dp) to enable the effect.
/// The card disarms automatically after the toggle fires or on release.
/// A release without any drag is treated as a plain long press and forwards
/// the event to the [onLongPress] callback (e.g. DSP library sheet).
class ChainBlockCard extends StatefulWidget {
  static const double width = 56;
  static const double height = 64;

  final _CardMode _mode;

  final ChainSlot? _slot;
  final ParametricEQ? _peq;

  final bool isSelected;
  final VoidCallback? onTap;
  final VoidCallback? onLongPress;
  final bool showDragHandle;

  /// Called with the requested enabled state after a long-press + drag.
  final ValueChanged<bool>? onSwipeEnable;

  /// Marks this block as the biggest CPU consumer while CPU is high.
  final bool isCpuHot;

  /// When true **and** the slot is bypassed, renders an 'IN NAM' badge
  /// instead of the icon, signalling that the cab IR is already included in
  /// the loaded amp+cab NAM capture. Only meaningful for the cab slot.
  final bool isAmpCabActive;

  /// When non-null, the slot has a custom DaisySP algorithm assigned: the
  /// source tag reads 'DSP' and this name replaces the slot name.
  final String? dspAlgoName;

  // ---- Named constructors ------------------------------------------------

  const ChainBlockCard.fromSlot({
    super.key,
    required ChainSlot slot,
    required this.isSelected,
    this.onTap,
    this.onLongPress,
    this.onSwipeEnable,
    this.showDragHandle = false,
    this.isAmpCabActive = false,
    this.isCpuHot = false,
    this.dspAlgoName,
  })  : _mode = _CardMode.slot,
        _slot = slot,
        _peq = null;

  const ChainBlockCard.peqSlot({
    super.key,
    required ParametricEQ peq,
    this.isSelected = false,
    this.onTap,
    this.onSwipeEnable,
    this.isCpuHot = false,
  })  : _mode = _CardMode.peq,
        _slot = null,
        _peq = peq,
        isAmpCabActive = false,
        onLongPress = null,
        dspAlgoName = null,
        showDragHandle = false;

  const ChainBlockCard.empty({
    super.key,
    this.onTap,
    this.onLongPress,
  })  : _mode = _CardMode.empty,
        _slot = null,
        _peq = null,
        isSelected = false,
        isAmpCabActive = false,
        isCpuHot = false,
        onSwipeEnable = null,
        dspAlgoName = null,
        showDragHandle = false;

  // ---- Derived display data ---------------------------------------------

  bool get isActive => switch (_mode) {
        _CardMode.slot  => _slot!.enabled,
        _CardMode.peq   => _peq!.enabled,
        _CardMode.empty => false,
      };

  /// Gear-type badge text (top-left).
  String get typeBadge {
    if (_mode == _CardMode.peq) return 'EQ';
    final capture = _slot?.loadedCapture;
    if (capture != null) return _badgeForGear(capture.gearType);
    return switch (_slot!.slotType) {
      EffectSlotType.wah    => 'WAH',
      EffectSlotType.comp   => 'COMP',
      EffectSlotType.efx    => 'DRV',
      EffectSlotType.nam    => 'AMP',
      EffectSlotType.eq     => 'EQ',
      EffectSlotType.gate   => 'GATE',
      EffectSlotType.mod    => 'MOD',
      EffectSlotType.delay  => 'DLY',
      EffectSlotType.reverb => 'RVB',
      EffectSlotType.cab    => 'CAB',
      EffectSlotType.sr     => 'S/R',
    };
  }

  static String _badgeForGear(NamGearType gear) => switch (gear) {
        NamGearType.amp    => 'AMP',
        NamGearType.ampCab => 'AMP',
        NamGearType.cab    => 'CAB',
        NamGearType.drive  => 'DRV',
        NamGearType.comp   => 'COMP',
        NamGearType.gate   => 'GATE',
        NamGearType.mod    => 'MOD',
        NamGearType.delay  => 'DLY',
        NamGearType.reverb => 'RVB',
        NamGearType.eq     => 'EQ',
        NamGearType.multi  => 'MLT',
        NamGearType.pedal  => 'PDL',
      };

  /// Source tag text (top-right): NAM, DSP or STK.
  String get sourceTag {
    if (_mode == _CardMode.slot) {
      if (dspAlgoName != null) return 'DSP';
      if (_slot!.loadedCapture != null ||
          _slot.slotType == EffectSlotType.nam) {
        return 'NAM';
      }
    }
    return 'STK';
  }

  String get blockName {
    if (_mode == _CardMode.peq) return 'PARAM EQ';
    final capture = _slot!.loadedCapture;
    if (capture != null) return capture.name;
    if (dspAlgoName != null) return dspAlgoName!.toUpperCase();
    return _slot.slotType.shortName;
  }

  _IconKind get _iconKind {
    if (_mode == _CardMode.peq) return _IconKind.eq;
    final capture = _slot!.loadedCapture;
    if (capture != null) {
      return switch (capture.gearType) {
        NamGearType.amp || NamGearType.ampCab => _IconKind.amp,
        NamGearType.cab    => _IconKind.cab,
        NamGearType.drive  => _IconKind.drive,
        NamGearType.comp   => _IconKind.comp,
        NamGearType.gate   => _IconKind.gate,
        NamGearType.mod    => _IconKind.mod,
        NamGearType.delay  => _IconKind.delay,
        NamGearType.reverb => _IconKind.reverb,
        NamGearType.eq     => _IconKind.eq,
        NamGearType.multi || NamGearType.pedal => _IconKind.drive,
      };
    }
    return switch (_slot.slotType) {
      EffectSlotType.wah    => _IconKind.wah,
      EffectSlotType.comp   => _IconKind.comp,
      EffectSlotType.efx    => _IconKind.drive,
      EffectSlotType.nam    => _IconKind.amp,
      EffectSlotType.eq     => _IconKind.eq,
      EffectSlotType.gate   => _IconKind.gate,
      EffectSlotType.mod    => _IconKind.mod,
      EffectSlotType.delay  => _IconKind.delay,
      EffectSlotType.reverb => _IconKind.reverb,
      EffectSlotType.cab    => _IconKind.cab,
      EffectSlotType.sr     => _IconKind.sendReturn,
    };
  }

  /// Border colour + width, in priority order: selected, CPU hot, active,
  /// inactive.
  (Color, double) get _border {
    if (isSelected) return (BossColors.blockSelected, 2);
    if (isCpuHot) return (BossColors.ledRed, 2);
    if (isActive) return (BossColors.statusGreen, 2);
    return (BossColors.blockInactive, 1);
  }

  @override
  State<ChainBlockCard> createState() => _ChainBlockCardState();
}

// ---------------------------------------------------------------------------
// State: long-press-to-arm then drag gesture + pulse animation
// ---------------------------------------------------------------------------

class _ChainBlockCardState extends State<ChainBlockCard>
    with SingleTickerProviderStateMixin {
  /// True once the long press fires and before the gesture completes.
  bool _isArmed = false;

  /// True once the drag threshold is crossed; prevents [onLongPress] from
  /// opening the DSP sheet when the user intended to toggle.
  bool _toggleFired = false;

  late final AnimationController _pulseCtrl;
  late final Animation<double> _pulseOpacity;

  /// Minimum vertical displacement (dp) from the long-press origin to trigger
  /// the toggle.
  static const double _dragThreshold = 20.0;

  @override
  void initState() {
    super.initState();
    _pulseCtrl = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 300),
    );
    // Single pulse: 0.0 → 0.8 → 0.0 over the full duration.
    _pulseOpacity = TweenSequence<double>([
      TweenSequenceItem(tween: Tween(begin: 0.0, end: 0.8), weight: 1),
      TweenSequenceItem(tween: Tween(begin: 0.8, end: 0.0), weight: 1),
    ]).animate(_pulseCtrl);
  }

  @override
  void dispose() {
    _pulseCtrl.dispose();
    super.dispose();
  }

  // ---- Gesture handlers --------------------------------------------------

  void _onLongPressStart(LongPressStartDetails _) {
    setState(() {
      _isArmed = true;
      _toggleFired = false;
    });
    _pulseCtrl.forward(from: 0);
    HapticFeedback.mediumImpact();
  }

  void _onLongPressMoveUpdate(LongPressMoveUpdateDetails details) {
    if (!_isArmed || _toggleFired) return;
    final dy = details.localOffsetFromOrigin.dy;
    if (dy.abs() < _dragThreshold) return;
    // Drag UP (dy < 0) → bypass (enabled = false).
    // Drag DOWN (dy > 0) → enable (enabled = true).
    final enabled = dy > 0;
    _toggleFired = true;
    widget.onSwipeEnable?.call(enabled);
    HapticFeedback.lightImpact();
    _pulseCtrl.stop();
    _pulseCtrl.reset();
    setState(() => _isArmed = false);
  }

  void _onLongPressEnd(LongPressEndDetails _) {
    // No drag occurred → treat the release as a plain long press.
    if (!_toggleFired) widget.onLongPress?.call();
    _pulseCtrl.stop();
    _pulseCtrl.reset();
    setState(() {
      _isArmed = false;
      _toggleFired = false;
    });
  }

  void _onLongPressCancel() {
    _pulseCtrl.stop();
    _pulseCtrl.reset();
    setState(() {
      _isArmed = false;
      _toggleFired = false;
    });
  }

  // ---- Build -------------------------------------------------------------

  @override
  Widget build(BuildContext context) {
    final Widget face =
        widget._mode == _CardMode.empty ? const _EmptyPad() : _buildFace();

    // For swipeable cards, overlay the arm-pulse ring on top of the face.
    Widget cardBody = face;
    if (widget.onSwipeEnable != null) {
      cardBody = Stack(
        children: [
          face,
          Positioned.fill(
            child: IgnorePointer(
              child: AnimatedBuilder(
                animation: _pulseCtrl,
                builder: (_, __) => Container(
                  decoration: BoxDecoration(
                    borderRadius:
                        const BorderRadius.all(Radius.circular(10)),
                    border: Border.all(
                      color: Colors.white
                          .withValues(alpha: _pulseOpacity.value),
                      width: 2,
                    ),
                  ),
                ),
              ),
            ),
          ),
        ],
      );
    }

    final Widget column = Column(
      mainAxisSize: MainAxisSize.min,
      children: [
        SizedBox(
          width: ChainBlockCard.width,
          height: ChainBlockCard.height,
          child: cardBody,
        ),
        if (widget.showDragHandle) const _DragHandle(),
      ],
    );

    // Swipeable cards get the long-press-to-arm gesture; the [onLongPress]
    // callback is forwarded from [_onLongPressEnd] when no drag occurred.
    if (widget.onSwipeEnable != null) {
      return GestureDetector(
        behavior: HitTestBehavior.opaque,
        onTap: widget.onTap,
        onLongPressStart: _onLongPressStart,
        onLongPressMoveUpdate: _onLongPressMoveUpdate,
        onLongPressEnd: _onLongPressEnd,
        onLongPressCancel: _onLongPressCancel,
        child: column,
      );
    }

    return GestureDetector(
      onTap: widget.onTap,
      onLongPress: widget.onLongPress,
      child: column,
    );
  }

  Widget _buildFace() {
    final (borderColor, borderWidth) = widget._border;
    final showInNamBadge = widget.isAmpCabActive && !widget.isActive;
    const radius = BorderRadius.all(Radius.circular(10));

    return AnimatedContainer(
      duration: const Duration(milliseconds: 150),
      decoration: BoxDecoration(
        borderRadius: radius,
        gradient: const LinearGradient(
          begin: Alignment.topCenter,
          end: Alignment.bottomCenter,
          colors: [Color(0xFF5A6269), Color(0xFF3F444A)],
        ),
        boxShadow: [
          const BoxShadow(
            color: Color(0x99000000),
            offset: Offset(0, 2),
            blurRadius: 4,
          ),
          if (widget.isSelected)
            BoxShadow(
              color: BossColors.blockSelected.withValues(alpha: 0.5),
              blurRadius: 10,
            ),
        ],
      ),
      foregroundDecoration: BoxDecoration(
        borderRadius: radius,
        border: Border.all(color: borderColor, width: borderWidth),
      ),
      child: Stack(
        children: [
          Positioned(
              left: 4, top: 4, child: _TypeBadge(text: widget.typeBadge)),
          Positioned(
              right: 4, top: 4, child: _SourceTag(text: widget.sourceTag)),
          // Icon area: 24 × 24 centred, LED at its top-right corner.
          Positioned(
            left: 0,
            right: 0,
            top: 20,
            height: 24,
            child: Center(
              child: showInNamBadge
                  ? const _InNamBadge()
                  : Opacity(
                      opacity: widget.isActive ? 1.0 : 0.45,
                      child: SizedBox(
                        width: 24,
                        height: 24,
                        child: _BlockIcon(kind: widget._iconKind),
                      ),
                    ),
            ),
          ),
          Positioned(
            left: ChainBlockCard.width / 2 + 12 + 1,
            top: 19,
            child: BossLed(isOn: widget.isActive, size: 6),
          ),
          Positioned(
            left: 3,
            right: 3,
            bottom: 4,
            child: _NameLabel(text: widget.blockName),
          ),
        ],
      ),
    );
  }
}

enum _CardMode { slot, peq, empty }

// ---------------------------------------------------------------------------
// Face sub-widgets
// ---------------------------------------------------------------------------

class _TypeBadge extends StatelessWidget {
  const _TypeBadge({required this.text});
  final String text;

  @override
  Widget build(BuildContext context) {
    return Container(
      width: 20,
      height: 14,
      padding: const EdgeInsets.symmetric(horizontal: 1.5),
      decoration: BoxDecoration(
        color: Colors.black.withValues(alpha: 0.45),
        borderRadius: BorderRadius.circular(3),
      ),
      alignment: Alignment.center,
      child: FittedBox(
        fit: BoxFit.scaleDown,
        child: Text(
          text,
          maxLines: 1,
          style: const TextStyle(
            fontSize: 6.5,
            fontWeight: FontWeight.w700,
            letterSpacing: 0.2,
            color: BossColors.textPrimary,
          ),
        ),
      ),
    );
  }
}

class _SourceTag extends StatelessWidget {
  const _SourceTag({required this.text});
  final String text;

  Color get _color => switch (text) {
        'NAM' => BossColors.sourceNam,
        'DSP' => BossColors.sourceDsp,
        _     => BossColors.sourceStock,
      };

  @override
  Widget build(BuildContext context) {
    return Container(
      width: 14,
      height: 10,
      decoration: BoxDecoration(
        color: _color,
        borderRadius: BorderRadius.circular(2.5),
      ),
      alignment: Alignment.center,
      child: FittedBox(
        fit: BoxFit.scaleDown,
        child: Text(
          text,
          maxLines: 1,
          style: const TextStyle(
            fontSize: 5,
            fontWeight: FontWeight.w700,
            color: BossColors.textPrimary,
          ),
        ),
      ),
    );
  }
}

class _NameLabel extends StatelessWidget {
  const _NameLabel({required this.text});
  final String text;

  static const _style = TextStyle(
    fontSize: 10,
    fontWeight: FontWeight.w700,
    letterSpacing: 0.3,
    color: BossColors.textPrimary,
  );

  @override
  Widget build(BuildContext context) {
    // Short labels shrink to fit; long capture names ellipsize instead of
    // becoming unreadably small.
    final label = Text(
      text,
      maxLines: 1,
      softWrap: false,
      overflow: text.length <= 9 ? TextOverflow.visible : TextOverflow.ellipsis,
      textAlign: TextAlign.center,
      style: _style,
    );
    if (text.length > 9) return label;
    return FittedBox(fit: BoxFit.scaleDown, child: label);
  }
}

class _InNamBadge extends StatelessWidget {
  const _InNamBadge();

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 4, vertical: 2),
      decoration: BoxDecoration(
        color: BossColors.bankTeal.withValues(alpha: 0.12),
        borderRadius: BorderRadius.circular(4),
        border: Border.all(color: BossColors.bankTeal.withValues(alpha: 0.5)),
      ),
      child: const Text(
        'IN NAM',
        style: TextStyle(
          fontSize: 7,
          letterSpacing: 0.9,
          fontWeight: FontWeight.w700,
          color: BossColors.bankTeal,
        ),
      ),
    );
  }
}

class _DragHandle extends StatelessWidget {
  const _DragHandle();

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
              color: BossColors.textDim.withValues(alpha: 0.5),
            ),
          ),
        ),
      ),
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
    return Container(
      decoration: BoxDecoration(
        color: BossColors.surfaceDarker,
        borderRadius: BorderRadius.circular(10),
      ),
      child: CustomPaint(
        painter: _DashedBorderPainter(
          color: BossColors.outline.withValues(alpha: 0.6),
          borderRadius: 10,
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
                color: BossColors.textPrimary.withValues(alpha: 0.6),
              ),
              const SizedBox(height: 2),
              Text(
                'TAP TO\nADD',
                textAlign: TextAlign.center,
                style: TextStyle(
                  fontSize: 7,
                  letterSpacing: 0.8,
                  height: 1.3,
                  color: BossColors.textPrimary.withValues(alpha: 0.6),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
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

// ---------------------------------------------------------------------------
// Block icons — 24 × 24, 1.5 dp white strokes
// ---------------------------------------------------------------------------

enum _IconKind {
  gate,
  comp,
  drive,
  amp,
  eq,
  mod,
  delay,
  reverb,
  cab,
  wah,
  sendReturn,
}

class _BlockIcon extends StatelessWidget {
  const _BlockIcon({required this.kind});
  final _IconKind kind;

  @override
  Widget build(BuildContext context) {
    // TODO(icons): custom send/return painter (two opposed arrows into a jack).
    if (kind == _IconKind.sendReturn) {
      return const Icon(
        Icons.swap_horiz,
        size: 22,
        color: BossColors.textPrimary,
      );
    }
    return CustomPaint(painter: _BlockIconPainter(kind));
  }
}

class _BlockIconPainter extends CustomPainter {
  const _BlockIconPainter(this.kind);
  final _IconKind kind;

  static const _color = BossColors.textPrimary;

  Paint get _stroke => Paint()
    ..color = _color
    ..strokeWidth = 1.5
    ..style = PaintingStyle.stroke
    ..strokeCap = StrokeCap.round
    ..strokeJoin = StrokeJoin.round;

  Paint _faded(double alpha) => _stroke..color = _color.withValues(alpha: alpha);

  @override
  void paint(Canvas canvas, Size size) {
    // Painters are authored on a 24 × 24 grid.
    canvas.scale(size.width / 24, size.height / 24);
    switch (kind) {
      case _IconKind.gate:
        _gate(canvas);
      case _IconKind.comp:
        _comp(canvas);
      case _IconKind.drive:
        _drive(canvas);
      case _IconKind.amp:
        _amp(canvas);
      case _IconKind.eq:
        _eq(canvas);
      case _IconKind.mod:
        _mod(canvas);
      case _IconKind.delay:
        _delay(canvas);
      case _IconKind.reverb:
        _reverb(canvas);
      case _IconKind.cab:
        _cab(canvas);
      case _IconKind.wah:
        _wah(canvas);
      case _IconKind.sendReturn:
        break;
    }
  }

  /// Step function: open level, sharp drop at the threshold, closed level.
  void _gate(Canvas c) {
    c.drawPath(
      Path()
        ..moveTo(2, 7)
        ..lineTo(12, 7)
        ..lineTo(12, 18)
        ..lineTo(22, 18),
      _stroke,
    );
    _dashedLine(c, const Offset(12, 3), const Offset(12, 21), _faded(0.4));
  }

  /// Transfer curve: 1:1 below the knee, flattened above it.
  void _comp(Canvas c) {
    final axis = _faded(0.35);
    c.drawLine(const Offset(3, 3), const Offset(3, 21), axis);
    c.drawLine(const Offset(3, 21), const Offset(21, 21), axis);
    c.drawPath(
      Path()
        ..moveTo(3, 21)
        ..lineTo(11, 13)
        ..quadraticBezierTo(13, 11, 16, 10)
        ..lineTo(21, 8.5),
      _stroke,
    );
    _dashedLine(c, const Offset(3, 21), const Offset(21, 3), _faded(0.3));
  }

  /// Sine wave with its peaks clipped flat.
  void _drive(Canvas c) {
    final path = Path();
    const steps = 48;
    for (var i = 0; i <= steps; i++) {
      final t = i / steps;
      final x = 2 + t * 20;
      final s = (math.sin(t * 2 * math.pi) * 1.6).clamp(-1.0, 1.0);
      final y = 12 - s * 6;
      i == 0 ? path.moveTo(x, y) : path.lineTo(x, y);
    }
    c.drawPath(path, _stroke);
    final guide = _faded(0.3);
    c.drawLine(const Offset(2, 6), const Offset(22, 6), guide);
    c.drawLine(const Offset(2, 18), const Offset(22, 18), guide);
  }

  /// Combo amp: cabinet outline, control strip with knobs, speaker circle.
  void _amp(Canvas c) {
    c.drawRRect(
      RRect.fromRectAndRadius(
        const Rect.fromLTWH(3, 3, 18, 18),
        const Radius.circular(2.5),
      ),
      _stroke,
    );
    c.drawLine(const Offset(3, 8), const Offset(21, 8), _stroke);
    final knob = Paint()..color = _color;
    for (final x in [7.0, 10.5, 14.0]) {
      c.drawCircle(Offset(x, 5.5), 0.9, knob);
    }
    c.drawCircle(const Offset(12, 14.5), 4.2, _stroke);
    c.drawCircle(const Offset(12, 14.5), 1.2, knob);
  }

  /// Frequency response with a low boost, mid scoop and high boost.
  void _eq(Canvas c) {
    c.drawLine(const Offset(2, 12), const Offset(22, 12), _faded(0.3));
    c.drawPath(
      Path()
        ..moveTo(2, 12)
        ..cubicTo(4, 12, 5, 6, 7.5, 6)
        ..cubicTo(10, 6, 10.5, 17, 13, 17)
        ..cubicTo(15.5, 17, 16, 8, 18.5, 8)
        ..cubicTo(20, 8, 21, 12, 22, 12),
      _stroke,
    );
  }

  /// Sine wave over a double-headed LFO arrow.
  void _mod(Canvas c) {
    final path = Path();
    const steps = 48;
    for (var i = 0; i <= steps; i++) {
      final t = i / steps;
      final x = 2 + t * 20;
      final y = 9 - math.sin(t * 4 * math.pi) * 4.5;
      i == 0 ? path.moveTo(x, y) : path.lineTo(x, y);
    }
    c.drawPath(path, _stroke);
    final arrow = _faded(0.75);
    c.drawLine(const Offset(5, 19), const Offset(19, 19), arrow);
    c.drawPath(
      Path()
        ..moveTo(7.5, 16.5)
        ..lineTo(5, 19)
        ..lineTo(7.5, 21.5),
      arrow,
    );
    c.drawPath(
      Path()
        ..moveTo(16.5, 16.5)
        ..lineTo(19, 19)
        ..lineTo(16.5, 21.5),
      arrow,
    );
  }

  /// A note followed by two smaller, fading echoes.
  void _delay(Canvas c) {
    void note(double x, double baseline, double scale, double alpha) {
      final paint = Paint()..color = _color.withValues(alpha: alpha);
      final stem = _faded(alpha)..strokeWidth = 1.5 * scale.clamp(0.7, 1.0);
      final headW = 5.0 * scale;
      final headH = 3.6 * scale;
      final head = Rect.fromCenter(
        center: Offset(x, baseline),
        width: headW,
        height: headH,
      );
      c.drawOval(head, paint);
      c.drawLine(
        Offset(x + headW / 2 - 0.5, baseline),
        Offset(x + headW / 2 - 0.5, baseline - 13 * scale),
        stem,
      );
    }

    note(5.5, 18, 1.0, 1.0);
    note(12.5, 17, 0.78, 0.6);
    note(18.5, 16, 0.6, 0.35);
  }

  /// Source point with arcs radiating outward.
  void _reverb(Canvas c) {
    c.drawCircle(const Offset(5, 12), 1.6, Paint()..color = _color);
    for (var i = 0; i < 3; i++) {
      final r = 5.0 + i * 5.0;
      c.drawArc(
        Rect.fromCircle(center: const Offset(5, 12), radius: r),
        -math.pi / 3.2,
        2 * math.pi / 3.2,
        false,
        _faded(1.0 - i * 0.28),
      );
    }
  }

  /// Cabinet box with a speaker cone and dust cap.
  void _cab(Canvas c) {
    c.drawRRect(
      RRect.fromRectAndRadius(
        const Rect.fromLTWH(3, 3, 18, 18),
        const Radius.circular(2.5),
      ),
      _stroke,
    );
    c.drawCircle(const Offset(12, 12), 6, _stroke);
    c.drawCircle(const Offset(12, 12), 3, _faded(0.6));
    c.drawCircle(const Offset(12, 12), 1.2, Paint()..color = _color);
  }

  /// Narrow band-pass peak with a sweep arrow under it.
  void _wah(Canvas c) {
    c.drawPath(
      Path()
        ..moveTo(2, 15)
        ..cubicTo(9, 15, 10, 4, 13, 4)
        ..cubicTo(16, 4, 17, 15, 22, 15),
      _stroke,
    );
    c.drawPath(
      Path()
        ..moveTo(3, 13)
        ..cubicTo(6, 13, 6.5, 8, 8, 8)
        ..cubicTo(9.5, 8, 10, 13, 13, 13),
      _faded(0.35),
    );
    final arrow = _faded(0.75);
    c.drawLine(const Offset(7, 20), const Offset(18, 20), arrow);
    c.drawPath(
      Path()
        ..moveTo(15.5, 17.5)
        ..lineTo(18, 20)
        ..lineTo(15.5, 22.5),
      arrow,
    );
  }

  void _dashedLine(Canvas c, Offset a, Offset b, Paint paint) {
    const dash = 1.6;
    const gap = 1.6;
    final total = (b - a).distance;
    final dir = (b - a) / total;
    for (double d = 0; d < total; d += dash + gap) {
      final end = math.min(d + dash, total);
      c.drawLine(a + dir * d, a + dir * end, paint..strokeCap = StrokeCap.butt);
    }
  }

  @override
  bool shouldRepaint(_BlockIconPainter old) => old.kind != kind;
}

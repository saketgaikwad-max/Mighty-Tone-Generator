import 'dart:math';
import 'package:flutter/material.dart';
import '../core/theme/boss_theme.dart';

/// Horizontal fader control — matches the `.fader` CSS class.
///
/// Grid layout: label (62px) | track | readout (46px).
/// Track has rounded rail with inset shadow, tick marks, and a draggable
/// metallic handle. Readout is an LCD-style box with ShareTechMono text.
/// Vertical drag reduces sensitivity (precision mode).
class BossFader extends StatefulWidget {
  const BossFader({
    super.key,
    required this.label,
    required this.value,
    this.min = 0.0,
    this.max = 100.0,
    this.onChanged,
    this.showHelp = false,
    this.onHelpTap,
    this.unit = '',
    this.tickCount = 10,
    this.formatValue,
  });

  final String label;
  final double value;
  final double min;
  final double max;
  final ValueChanged<double>? onChanged;
  final bool showHelp;
  final VoidCallback? onHelpTap;
  final String unit;
  final int tickCount;

  /// Custom value formatter. If null, displays rounded int.
  final String Function(double)? formatValue;

  @override
  State<BossFader> createState() => _BossFaderState();
}

class _BossFaderState extends State<BossFader> {
  double? _dragStartY;
  double _sensitivity = 1.0;

  double get _fraction =>
      ((widget.value - widget.min) / (widget.max - widget.min)).clamp(0.0, 1.0);

  String get _displayValue {
    if (widget.formatValue != null) return widget.formatValue!(widget.value);
    return '${widget.value.round()}${widget.unit}';
  }

  void _handleDrag(Offset localPos, double trackWidth) {
    const handleHalf = 14.0;
    final usable = trackWidth - handleHalf * 2;
    final frac = ((localPos.dx - handleHalf) / usable).clamp(0.0, 1.0);
    final newVal = widget.min + frac * (widget.max - widget.min);
    widget.onChanged?.call(newVal);
  }

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      height: 40,
      child: Row(
        children: [
          // Label column (62px)
          SizedBox(
            width: 62,
            child: Row(
              children: [
                if (widget.showHelp)
                  GestureDetector(
                    onTap: widget.onHelpTap,
                    child: Container(
                      width: 14,
                      height: 14,
                      margin: const EdgeInsets.only(right: 6),
                      decoration: BoxDecoration(
                        shape: BoxShape.circle,
                        border: Border.all(
                          color: const Color(0xFF727A80),
                          width: 1.5,
                        ),
                      ),
                      alignment: Alignment.center,
                      child: const Text(
                        '?',
                        style: TextStyle(
                          fontSize: 8,
                          color: BossColors.textSecondary,
                        ),
                      ),
                    ),
                  ),
                Expanded(
                  child: Text(
                    widget.label,
                    style: const TextStyle(
                      fontSize: 9,
                      fontWeight: FontWeight.w600,
                      letterSpacing: 1.4,
                      color: BossColors.textPrimary,
                    ),
                    overflow: TextOverflow.ellipsis,
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(width: 10),
          // Track
          Expanded(
            child: LayoutBuilder(
              builder: (context, constraints) {
                final trackWidth = constraints.maxWidth;
                return GestureDetector(
                  onPanStart: (d) {
                    _dragStartY = d.localPosition.dy;
                    _sensitivity = 1.0;
                    _handleDrag(d.localPosition, trackWidth);
                  },
                  onPanUpdate: (d) {
                    // Vertical offset reduces sensitivity
                    final dy = (d.localPosition.dy - 20).abs();
                    _sensitivity = 1.0 / (1.0 + dy * 0.03);
                    final frac = _fraction;
                    final delta =
                        d.delta.dx / (trackWidth - 28) * _sensitivity;
                    final newFrac = (frac + delta).clamp(0.0, 1.0);
                    final newVal =
                        widget.min + newFrac * (widget.max - widget.min);
                    widget.onChanged?.call(newVal);
                  },
                  child: SizedBox(
                    height: 40,
                    child: CustomPaint(
                      painter: _TrackPainter(
                        fraction: _fraction,
                        tickCount: widget.tickCount,
                      ),
                      size: Size(trackWidth, 40),
                    ),
                  ),
                );
              },
            ),
          ),
          const SizedBox(width: 10),
          // Readout (46px)
          Container(
            width: 46,
            padding: const EdgeInsets.symmetric(vertical: 4),
            decoration: BoxDecoration(
              color: BossColors.lcd,
              borderRadius: BorderRadius.circular(6),
              boxShadow: const [
                BoxShadow(
                  color: Color(0xCC000000),
                  offset: Offset(0, 2),
                  blurRadius: 8,
                  blurStyle: BlurStyle.inner,
                ),
                BoxShadow(
                  color: Color(0x80000000),
                  offset: Offset(0, 2),
                  blurRadius: 6,
                ),
              ],
            ),
            alignment: Alignment.center,
            child: Text(
              _displayValue,
              style: const TextStyle(
                fontFamily: 'ShareTechMono',
                fontSize: 13,
                color: BossColors.segLit,
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _TrackPainter extends CustomPainter {
  _TrackPainter({required this.fraction, required this.tickCount});
  final double fraction;
  final int tickCount;

  @override
  void paint(Canvas canvas, Size size) {
    final railH = 14.0;
    final railY = (size.height - railH) / 2;
    final railRect = RRect.fromRectAndRadius(
      Rect.fromLTWH(0, railY, size.width, railH),
      const Radius.circular(7),
    );

    // Rail background
    canvas.drawRRect(
      railRect,
      Paint()..color = BossColors.track,
    );
    // Rail border
    canvas.drawRRect(
      railRect,
      Paint()
        ..color = const Color(0xFF414A5E)
        ..style = PaintingStyle.stroke
        ..strokeWidth = 1,
    );
    // Rail inset shadow (top)
    canvas.drawRRect(
      RRect.fromRectAndRadius(
        Rect.fromLTWH(1, railY + 1, size.width - 2, railH / 2),
        const Radius.circular(7),
      ),
      Paint()
        ..color = Colors.black.withOpacity(0.35)
        ..maskFilter = const MaskFilter.blur(BlurStyle.normal, 2),
    );

    // Center groove line
    final grooveY = size.height / 2;
    canvas.drawLine(
      Offset(10, grooveY),
      Offset(size.width - 10, grooveY),
      Paint()
        ..color = BossColors.trackGroove
        ..strokeWidth = 2,
    );

    // Tick marks (top and bottom)
    final tickPaint = Paint()
      ..color = const Color(0xFFFBFFFF).withOpacity(0.75)
      ..strokeWidth = 2;
    final tickArea = size.width - 8;
    for (int i = 0; i <= tickCount; i++) {
      final x = 4 + (tickArea * i / tickCount);
      // Top ticks
      canvas.drawLine(Offset(x, 5), Offset(x, 10), tickPaint);
      // Bottom ticks
      canvas.drawLine(
        Offset(x, size.height - 10),
        Offset(x, size.height - 5),
        tickPaint,
      );
    }

    // Handle position
    const handleW = 28.0;
    const handleH = 18.0;
    final handleX = 14 + fraction * (size.width - 28);
    final handleY = size.height / 2;

    // Handle (metallic rectangle, drawn rotated 90deg like the CSS)
    final handleRect = RRect.fromRectAndRadius(
      Rect.fromCenter(
        center: Offset(handleX, handleY),
        width: handleW,
        height: handleH,
      ),
      const Radius.circular(3),
    );

    // Handle gradient (metallic)
    canvas.drawRRect(
      handleRect,
      Paint()
        ..shader = LinearGradient(
          begin: Alignment.topCenter,
          end: Alignment.bottomCenter,
          colors: [
            const Color(0xFFF0F4F8),
            const Color(0xFFC2C8D0),
            const Color(0xFFB0B4BC),
          ],
        ).createShader(handleRect.outerRect),
    );

    // Handle shadow
    canvas.drawRRect(
      handleRect,
      Paint()
        ..color = Colors.black.withOpacity(0.35)
        ..maskFilter = const MaskFilter.blur(BlurStyle.normal, 2)
        ..style = PaintingStyle.stroke
        ..strokeWidth = 0.5,
    );

    // Handle highlight line
    canvas.drawLine(
      Offset(handleX, handleY - handleH / 2 + 3),
      Offset(handleX, handleY + handleH / 2 - 3),
      Paint()
        ..color = Colors.white.withOpacity(0.6)
        ..strokeWidth = 1.5
        ..strokeCap = StrokeCap.round,
    );
  }

  @override
  bool shouldRepaint(_TrackPainter old) =>
      old.fraction != fraction || old.tickCount != tickCount;
}

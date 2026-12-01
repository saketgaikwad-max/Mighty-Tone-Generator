import 'package:flutter/material.dart';

import '../core/theme/boss_theme.dart';

/// Vertical LED-column meter (OUT / CPU).
///
/// 16 stacked segments filling from the bottom: segments 1–10 teal,
/// 11–13 amber, 14–16 red. When [connected] is false every segment is
/// unlit and no readout is shown.
class BossVerticalMeter extends StatelessWidget {
  const BossVerticalMeter({
    super.key,
    required this.value,
    required this.label,
    this.connected = true,
  });

  /// Fill level, 0.0–1.0.
  final double value;
  final String label;
  final bool connected;

  static const int segmentCount = 16;
  static const double width = 28;
  static const double _segmentWidth = 10;
  static const double _segmentHeight = 6;
  static const double _segmentGap = 1;
  static const double _columnHeight =
      segmentCount * _segmentHeight + (segmentCount - 1) * _segmentGap;

  /// Colour of the 1-based [segment] when lit.
  static Color litColorFor(int segment) {
    if (segment <= 10) return BossColors.led;
    if (segment <= 13) return BossColors.meterYellow;
    return BossColors.meterRed;
  }

  /// Number of lit segments for [value].
  static int litCountFor(double value) =>
      (value.clamp(0.0, 1.0) * segmentCount).round();

  static const _labelStyle = TextStyle(
    fontSize: 7,
    fontWeight: FontWeight.w600,
    letterSpacing: 1.0,
    color: BossColors.textDim,
  );

  @override
  Widget build(BuildContext context) {
    final lit = connected ? litCountFor(value) : 0;
    return SizedBox(
      width: width,
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Text(label, style: _labelStyle, maxLines: 1),
          const SizedBox(height: 3),
          Container(
            width: width,
            padding: const EdgeInsets.symmetric(vertical: 4),
            decoration: BoxDecoration(
              color: BossColors.recess,
              borderRadius: BorderRadius.circular(5),
              boxShadow: const [
                BoxShadow(
                  color: Color(0xCC000000),
                  offset: Offset(0, 1),
                  blurRadius: 3,
                  blurStyle: BlurStyle.inner,
                ),
              ],
            ),
            child: Center(
              child: CustomPaint(
                size: const Size(_segmentWidth, _columnHeight),
                painter: _SegmentPainter(lit: lit),
              ),
            ),
          ),
          const SizedBox(height: 3),
          Text(
            connected ? '${(value.clamp(0.0, 1.0) * 100).round()}%' : '',
            maxLines: 1,
            style: const TextStyle(
              fontFamily: 'ShareTechMono',
              fontSize: 8,
              color: BossColors.textPrimary,
            ),
          ),
        ],
      ),
    );
  }
}

class _SegmentPainter extends CustomPainter {
  const _SegmentPainter({required this.lit});

  final int lit;

  @override
  void paint(Canvas canvas, Size size) {
    const h = BossVerticalMeter._segmentHeight;
    const gap = BossVerticalMeter._segmentGap;
    for (var i = 0; i < BossVerticalMeter.segmentCount; i++) {
      final segment = i + 1;
      final top = size.height - segment * h - i * gap;
      final rect = RRect.fromRectAndRadius(
        Rect.fromLTWH(0, top, size.width, h),
        const Radius.circular(1),
      );
      final isLit = segment <= lit;
      final color =
          isLit ? BossVerticalMeter.litColorFor(segment) : BossColors.meterOff;
      if (isLit) {
        canvas.drawRRect(
          rect.inflate(1),
          Paint()
            ..color = color.withValues(alpha: 0.35)
            ..maskFilter = const MaskFilter.blur(BlurStyle.normal, 2),
        );
      }
      canvas.drawRRect(rect, Paint()..color = color);
    }
  }

  @override
  bool shouldRepaint(_SegmentPainter old) => old.lit != lit;
}

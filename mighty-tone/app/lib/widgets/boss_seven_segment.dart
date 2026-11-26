import 'package:flutter/material.dart';
import '../core/theme/boss_theme.dart';

/// Seven-segment digit display — SVG-style rendering.
///
/// Each digit has 7 segments (a-g). Active segments use segLit,
/// ghost/dim segments use segGhost, background is segBg.
/// Supports digits 0-9 and space. Used for BPM display, patch numbers.
class BossSevenSegment extends StatelessWidget {
  const BossSevenSegment({
    super.key,
    required this.text,
    this.digitWidth = 26.0,
    this.digitHeight = 46.0,
    this.gap = 8.0,
    this.padding = const EdgeInsets.symmetric(horizontal: 18, vertical: 14),
  });

  /// Text to display — only digits 0-9 and space.
  final String text;
  final double digitWidth;
  final double digitHeight;
  final double gap;
  final EdgeInsets padding;

  // Segment endpoints: [x1, y1, x2, y2] in a 44x72 viewbox
  static const _segments = {
    'a': [8.0, 4.0, 32.0, 4.0],
    'b': [36.0, 8.0, 36.0, 32.0],
    'c': [36.0, 40.0, 36.0, 64.0],
    'd': [8.0, 68.0, 32.0, 68.0],
    'e': [4.0, 40.0, 4.0, 64.0],
    'f': [4.0, 8.0, 4.0, 32.0],
    'g': [8.0, 36.0, 32.0, 36.0],
  };

  // Which segments are on for each digit
  static const _digitMap = [
    'abcdef',  // 0
    'bc',      // 1
    'abged',   // 2
    'abgcd',   // 3
    'fgbc',    // 4
    'afgcd',   // 5
    'afgedc',  // 6
    'abc',     // 7
    'abcdefg', // 8
    'abcdfg',  // 9
  ];

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: padding,
      decoration: BoxDecoration(
        color: BossColors.segBg,
        borderRadius: BorderRadius.circular(18),
        boxShadow: const [
          BoxShadow(
            color: Color(0x59000000),
            offset: Offset(0, 2),
            blurRadius: 6,
            blurStyle: BlurStyle.inner,
          ),
        ],
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          for (int i = 0; i < text.length; i++) ...[
            if (i > 0) SizedBox(width: gap),
            _DigitPainter(
              char: text[i],
              width: digitWidth,
              height: digitHeight,
            ),
          ],
        ],
      ),
    );
  }
}

class _DigitPainter extends StatelessWidget {
  const _DigitPainter({
    required this.char,
    required this.width,
    required this.height,
  });

  final String char;
  final double width;
  final double height;

  @override
  Widget build(BuildContext context) {
    return CustomPaint(
      size: Size(width, height),
      painter: _SevenSegPainter(char),
    );
  }
}

class _SevenSegPainter extends CustomPainter {
  _SevenSegPainter(this.char);
  final String char;

  @override
  void paint(Canvas canvas, Size size) {
    // Determine which segments are active
    final String activeSegs;
    if (char == ' ') {
      activeSegs = '';
    } else {
      final int? d = int.tryParse(char);
      activeSegs = d != null ? BossSevenSegment._digitMap[d] : '';
    }

    final sx = size.width / 44;
    final sy = size.height / 72;

    for (final entry in BossSevenSegment._segments.entries) {
      final isActive = activeSegs.contains(entry.key);
      final paint = Paint()
        ..color = isActive ? BossColors.segLit : BossColors.segGhost
        ..strokeWidth = 6.5 * sx
        ..strokeCap = StrokeCap.round;

      final pts = entry.value;
      canvas.drawLine(
        Offset((pts[0] + 2) * sx, pts[1] * sy),
        Offset((pts[2] + 2) * sx, pts[3] * sy),
        paint,
      );
    }
  }

  @override
  bool shouldRepaint(_SevenSegPainter old) => old.char != char;
}

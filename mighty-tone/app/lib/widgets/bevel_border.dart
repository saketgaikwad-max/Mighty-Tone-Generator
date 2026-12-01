import 'package:flutter/material.dart';

/// Paints a rounded 3D bevel edge with a different colour per side.
///
/// Flutter's [Border] cannot combine non-uniform side colours with a
/// `borderRadius` — it throws during paint and the decorated box's children
/// are never painted. Use this as a `foregroundPainter` instead.
class BevelBorderPainter extends CustomPainter {
  const BevelBorderPainter({
    required this.radius,
    required this.width,
    required this.top,
    required this.left,
    required this.bottom,
    required this.right,
  });

  final double radius;
  final double width;
  final Color top;
  final Color left;
  final Color bottom;
  final Color right;

  @override
  void paint(Canvas canvas, Size size) {
    if (size.isEmpty) return;
    final w = size.width;
    final h = size.height;
    final outer =
        RRect.fromRectAndRadius(Offset.zero & size, Radius.circular(radius));
    final ring = Path()
      ..fillType = PathFillType.evenOdd
      ..addRRect(outer)
      ..addRRect(outer.deflate(width));

    // 45° mitre depth; must stay within half the short side so regions
    // don't overlap.
    final k = (radius + width).clamp(0.0, (w < h ? w : h) / 2);

    void side(List<Offset> pts, Color color) {
      canvas.save();
      canvas.clipPath(Path()..addPolygon(pts, true));
      canvas.drawPath(ring, Paint()..color = color);
      canvas.restore();
    }

    side([Offset.zero, Offset(w, 0), Offset(w - k, k), Offset(k, k)], top);
    side([Offset(w, 0), Offset(w, h), Offset(w - k, h - k), Offset(w - k, k)],
        right);
    side([Offset(w, h), Offset(0, h), Offset(k, h - k), Offset(w - k, h - k)],
        bottom);
    side([Offset(0, h), Offset.zero, Offset(k, k), Offset(k, h - k)], left);
  }

  @override
  bool shouldRepaint(BevelBorderPainter old) =>
      old.radius != radius ||
      old.width != width ||
      old.top != top ||
      old.left != left ||
      old.bottom != bottom ||
      old.right != right;
}

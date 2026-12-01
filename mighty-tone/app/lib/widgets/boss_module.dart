import 'package:flutter/material.dart';
import '../core/theme/boss_theme.dart';
import 'bevel_border.dart';

/// Pedal enclosure card — the primary container widget.
///
/// Rounded card with enclosure gradient (top→bottom), 3D border,
/// inset shadow overlay, noise texture, and optional title bar.
/// Matches the `.module` CSS class from the mockup.
class BossModule extends StatelessWidget {
  const BossModule({
    super.key,
    required this.child,
    this.title,
    this.kicker,
    this.trailing,
    this.padding = const EdgeInsets.all(14),
    this.borderRadius = 22.0,
  });

  final Widget child;

  /// Optional header title (left side).
  final String? title;

  /// Optional kicker text (right side, small uppercase).
  final String? kicker;

  /// Optional trailing widget in the header (replaces kicker).
  final Widget? trailing;

  final EdgeInsets padding;
  final double borderRadius;

  static const double _bevelWidth = 2.0;

  @override
  Widget build(BuildContext context) {
    return CustomPaint(
      foregroundPainter: BevelBorderPainter(
        radius: borderRadius,
        width: _bevelWidth,
        top: Colors.white.withOpacity(0.22),
        left: Colors.white.withOpacity(0.14),
        bottom: Colors.black.withOpacity(0.5),
        right: Colors.black.withOpacity(0.3),
      ),
      child: _buildBody(),
    );
  }

  Widget _buildBody() {
    return Container(
      padding: const EdgeInsets.all(_bevelWidth),
      decoration: BoxDecoration(
        borderRadius: BorderRadius.circular(borderRadius),
        gradient: const LinearGradient(
          begin: Alignment.topCenter,
          end: Alignment.bottomCenter,
          colors: [BossColors.enclosureTop, BossColors.enclosureBottom],
        ),
        boxShadow: const [
          // Outer drop shadow for depth
          BoxShadow(
            color: Color(0x99000000),
            offset: Offset(0, 6),
            blurRadius: 24,
          ),
          BoxShadow(
            color: Color(0x66000000),
            offset: Offset(0, 2),
            blurRadius: 8,
          ),
        ],
      ),
      child: ClipRRect(
        borderRadius: BorderRadius.circular(borderRadius - 2),
        child: CustomPaint(
          // Background painter, like a CSS inset shadow: it must sit under
          // the content or it darkens every label in the module.
          painter: _ModuleOverlayPainter(),
          child: Padding(
            padding: padding,
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              mainAxisSize: MainAxisSize.min,
              children: [
                if (title != null || kicker != null || trailing != null)
                  Padding(
                    padding: const EdgeInsets.only(bottom: 12),
                    child: Row(
                      crossAxisAlignment: CrossAxisAlignment.end,
                      children: [
                        if (title != null)
                          Expanded(
                            child: Text(
                              title!,
                              style: const TextStyle(
                                fontSize: 17,
                                fontWeight: FontWeight.w500,
                                letterSpacing: 1,
                                color: BossColors.textPrimary,
                              ),
                            ),
                          ),
                        if (trailing != null) trailing!,
                        if (kicker != null && trailing == null)
                          Text(
                            kicker!,
                            textAlign: TextAlign.right,
                            style: const TextStyle(
                              fontSize: 8,
                              letterSpacing: 2,
                              height: 1.3,
                              color: BossColors.textPrimary,
                            ),
                          ),
                      ],
                    ),
                  ),
                child,
              ],
            ),
          ),
        ),
      ),
    );
  }
}

/// Paints the inset shadow overlay and noise texture on top of the module.
class _ModuleOverlayPainter extends CustomPainter {
  @override
  void paint(Canvas canvas, Size size) {
    final rect = Offset.zero & size;

    // --- Inset shadow overlay ---
    // Top inset
    canvas.drawRect(
      rect,
      Paint()
        ..shader = LinearGradient(
          begin: Alignment.topCenter,
          end: Alignment.center,
          colors: [
            Colors.black.withOpacity(0.40),
            Colors.transparent,
          ],
        ).createShader(rect),
    );
    // Bottom inset (lighter)
    canvas.drawRect(
      rect,
      Paint()
        ..shader = LinearGradient(
          begin: Alignment.bottomCenter,
          end: Alignment.center,
          colors: [
            Colors.black.withOpacity(0.18),
            Colors.transparent,
          ],
        ).createShader(rect),
    );
    // Left inset
    canvas.drawRect(
      rect,
      Paint()
        ..shader = LinearGradient(
          begin: Alignment.centerLeft,
          end: Alignment.center,
          colors: [
            Colors.black.withOpacity(0.14),
            Colors.transparent,
          ],
        ).createShader(rect),
    );
    // Right inset
    canvas.drawRect(
      rect,
      Paint()
        ..shader = LinearGradient(
          begin: Alignment.centerRight,
          end: Alignment.center,
          colors: [
            Colors.black.withOpacity(0.14),
            Colors.transparent,
          ],
        ).createShader(rect),
    );

    // --- Noise texture overlay (fractal noise) ---
    final noisePaint = Paint()..color = Colors.white.withOpacity(0.012);
    // Draw a subtle scatter of dots to simulate the noise texture
    final step = 4.0;
    for (double y = 0; y < size.height; y += step) {
      for (double x = 0; x < size.width; x += step) {
        if (_noise(x, y) > 0.52) {
          canvas.drawCircle(Offset(x, y), 0.6, noisePaint);
        }
      }
    }
  }

  /// Simple deterministic hash-based noise.
  double _noise(double x, double y) {
    int h = (x * 374761393 + y * 668265263).toInt();
    h = (h ^ (h >> 13)) * 1274126177;
    h = h ^ (h >> 16);
    return (h & 0xFFFF) / 65535.0;
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => false;
}

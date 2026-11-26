import 'package:flutter/material.dart';
import '../core/theme/boss_theme.dart';

/// Large stomp pad button — matches `.pad-recess` / `.pad` CSS.
///
/// Recessed outer container with inner pad. Active state shows blue glow.
/// Press animation. Used for looper transport, large actions.
class BossStompPad extends StatefulWidget {
  const BossStompPad({
    super.key,
    this.isActive = false,
    this.onTap,
    this.child,
    this.height = 118.0,
    this.width,
  });

  final bool isActive;
  final VoidCallback? onTap;

  /// Content displayed in the centre of the pad.
  final Widget? child;
  final double height;
  final double? width;

  @override
  State<BossStompPad> createState() => _BossStompPadState();
}

class _BossStompPadState extends State<BossStompPad> {
  bool _pressed = false;

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTapDown: (_) => setState(() => _pressed = true),
      onTapUp: (_) {
        setState(() => _pressed = false);
        widget.onTap?.call();
      },
      onTapCancel: () => setState(() => _pressed = false),
      child: Container(
        width: widget.width,
        height: widget.height,
        padding: const EdgeInsets.all(3),
        decoration: BoxDecoration(
          color: const Color(0xFF2C2C2C), // recess
          border: Border.all(
            color: const Color(0xFF363A3F), // recess-border
            width: 2,
          ),
          borderRadius: BorderRadius.circular(16),
          boxShadow: const [
            // Inset shadow on all sides (simulated)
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
        child: AnimatedContainer(
          duration: const Duration(milliseconds: 80),
          transform: Matrix4.translationValues(
            0,
            _pressed ? 1.0 : 0.0,
            0,
          ),
          decoration: BoxDecoration(
            borderRadius: BorderRadius.circular(13),
            gradient: const LinearGradient(
              begin: Alignment.topCenter,
              end: Alignment.bottomCenter,
              colors: [
                Color(0xFF5A6269), // pad-top
                Color(0xFF4C5158), // pad-bot
              ],
            ),
            border: Border.all(
              color: widget.isActive
                  ? BossColors.glowBlue
                  : const Color(0xFF8C8F97), // pad-border
              width: 2,
            ),
            boxShadow: widget.isActive
                ? [
                    BoxShadow(
                      color: BossColors.glowBlue.withOpacity(0.55),
                      blurRadius: 14,
                    ),
                    BoxShadow(
                      color: BossColors.glowBlue.withOpacity(0.35),
                      blurRadius: 10,
                      blurStyle: BlurStyle.inner,
                    ),
                  ]
                : [],
          ),
          alignment: Alignment.center,
          child: widget.child,
        ),
      ),
    );
  }
}

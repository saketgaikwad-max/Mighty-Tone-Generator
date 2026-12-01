import 'package:flutter/material.dart';
import '../core/theme/boss_theme.dart';
import 'bevel_border.dart';

/// Action pill button — matches `.action-btn` CSS.
///
/// Horizontal layout: icon + label. Enclosure gradient background with
/// highlight/shadow border (3D feel) and active press animation.
/// Used for Save, Share QR, Undo, Redo, etc.
class BossActionButton extends StatefulWidget {
  const BossActionButton({
    super.key,
    required this.label,
    this.icon,
    this.onTap,
    this.activeColor,
  });

  final String label;

  /// Optional icon widget displayed before the label.
  final Widget? icon;
  final VoidCallback? onTap;

  /// Latched-on background colour; null renders the normal grey enclosure.
  final Color? activeColor;

  @override
  State<BossActionButton> createState() => _BossActionButtonState();
}

class _BossActionButtonState extends State<BossActionButton> {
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
      child: Transform.translate(
        offset: Offset(0, _pressed ? 1.0 : 0.0),
        child: CustomPaint(
          foregroundPainter: BevelBorderPainter(
            radius: 20,
            width: 1.5,
            top: Colors.white.withOpacity(0.3),
            left: Colors.white.withOpacity(0.2),
            bottom: Colors.black.withOpacity(0.5),
            right: Colors.black.withOpacity(0.4),
          ),
          child: _buildBody(),
        ),
      ),
    );
  }

  Widget _buildBody() {
    final active = widget.activeColor;
    return AnimatedContainer(
        duration: const Duration(milliseconds: 80),
        padding: const EdgeInsets.symmetric(horizontal: 6.5, vertical: 8.5),
        constraints: const BoxConstraints(minHeight: 28),
        decoration: BoxDecoration(
          gradient: LinearGradient(
            begin: Alignment.topCenter,
            end: Alignment.bottomCenter,
            colors: active != null
                ? [active, Color.lerp(active, Colors.black, _pressed ? 0.35 : 0.2)!]
                : _pressed
                ? [
                    const Color(0xFF565D66),
                    const Color(0xFF4B5158),
                  ]
                : [
                    const Color(0xFF616972),
                    const Color(0xFF565D66),
                  ],
          ),
          borderRadius: BorderRadius.circular(20),
          boxShadow: [
            BoxShadow(
              color: Colors.black.withOpacity(0.5),
              offset: const Offset(0, 2),
              blurRadius: 4,
            ),
          ],
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            if (widget.icon != null) ...[
              IconTheme(
                data: IconThemeData(
                  color: BossColors.textPrimary.withOpacity(0.85),
                  size: 14,
                ),
                child: widget.icon!,
              ),
              const SizedBox(width: 5),
            ],
            Flexible(
              child: Text(
                widget.label,
                style: const TextStyle(
                  fontSize: 7.5,
                  letterSpacing: 0.5,
                  color: BossColors.textPrimary,
                ),
                overflow: TextOverflow.ellipsis,
              ),
            ),
          ],
        ),
    );
  }
}

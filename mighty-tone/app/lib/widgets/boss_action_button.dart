import 'package:flutter/material.dart';
import '../core/theme/boss_theme.dart';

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
  });

  final String label;

  /// Optional icon widget displayed before the label.
  final Widget? icon;
  final VoidCallback? onTap;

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
      child: AnimatedContainer(
        duration: const Duration(milliseconds: 80),
        transform: Matrix4.translationValues(
          0,
          _pressed ? 1.0 : 0.0,
          0,
        ),
        padding: const EdgeInsets.symmetric(horizontal: 5, vertical: 7),
        constraints: const BoxConstraints(minHeight: 28),
        decoration: BoxDecoration(
          gradient: LinearGradient(
            begin: Alignment.topCenter,
            end: Alignment.bottomCenter,
            colors: _pressed
                ? [
                    const Color(0xFF565D66),
                    const Color(0xFF4B5158),
                  ]
                : [
                    const Color(0xFF616972),
                    const Color(0xFF565D66),
                  ],
          ),
          border: Border(
            top: BorderSide(
              color: Colors.white.withOpacity(0.3),
              width: 1.5,
            ),
            left: BorderSide(
              color: Colors.white.withOpacity(0.2),
              width: 1.5,
            ),
            bottom: BorderSide(
              color: Colors.black.withOpacity(0.5),
              width: 1.5,
            ),
            right: BorderSide(
              color: Colors.black.withOpacity(0.4),
              width: 1.5,
            ),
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
      ),
    );
  }
}

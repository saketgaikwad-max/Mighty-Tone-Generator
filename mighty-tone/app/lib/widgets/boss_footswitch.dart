import 'package:flutter/material.dart';
import '../core/theme/boss_theme.dart';
import 'boss_led.dart';

/// Chrome stomp knob toggle — matches the `.fsw` CSS class.
///
/// Circular metallic button with radial gradient, LED above, label below.
/// Tap to toggle on/off with press-down animation.
/// Small and regular size variants.
class BossFootswitch extends StatefulWidget {
  const BossFootswitch({
    super.key,
    required this.isOn,
    required this.onToggle,
    this.label,
    this.isSmall = false,
  });

  final bool isOn;
  final VoidCallback onToggle;
  final String? label;
  final bool isSmall;

  @override
  State<BossFootswitch> createState() => _BossFootswitchState();
}

class _BossFootswitchState extends State<BossFootswitch> {
  bool _pressed = false;

  @override
  Widget build(BuildContext context) {
    final double knobSize = widget.isSmall ? 36.0 : 52.0;

    return GestureDetector(
      onTapDown: (_) => setState(() => _pressed = true),
      onTapUp: (_) {
        setState(() => _pressed = false);
        widget.onToggle();
      },
      onTapCancel: () => setState(() => _pressed = false),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          // LED above
          BossLed(isOn: widget.isOn, isBig: !widget.isSmall),
          SizedBox(height: widget.isSmall ? 5 : 8),
          // Chrome knob
          AnimatedContainer(
            duration: const Duration(milliseconds: 80),
            transform: Matrix4.translationValues(
              0,
              _pressed ? 2.0 : 0.0,
              0,
            ),
            child: Container(
              width: knobSize,
              height: knobSize,
              decoration: BoxDecoration(
                shape: BoxShape.circle,
                gradient: RadialGradient(
                  center: const Alignment(-0.3, -0.35),
                  radius: 0.9,
                  colors: [
                    BossColors.chromeLight,
                    BossColors.chromeMid,
                    BossColors.chromeDark,
                    const Color(0xFF585858),
                  ],
                  stops: const [0.0, 0.35, 0.7, 1.0],
                ),
                boxShadow: [
                  // Main drop shadow
                  BoxShadow(
                    color: Colors.black.withOpacity(0.5),
                    offset: const Offset(0, 2),
                    blurRadius: 4,
                  ),
                  // Subtle ring
                  BoxShadow(
                    color: Colors.black.withOpacity(0.3),
                    offset: const Offset(0, 4),
                    blurRadius: 8,
                  ),
                ],
              ),
              child: Container(
                margin: const EdgeInsets.all(3),
                decoration: BoxDecoration(
                  shape: BoxShape.circle,
                  gradient: RadialGradient(
                    center: const Alignment(-0.25, -0.3),
                    radius: 0.85,
                    colors: _pressed
                        ? [
                            BossColors.chromeDark,
                            const Color(0xFF505050),
                            const Color(0xFF404040),
                          ]
                        : [
                            const Color(0xFFE0E0E0),
                            BossColors.chromeMid,
                            BossColors.chromeDark,
                          ],
                  ),
                  border: Border.all(
                    color: const Color(0xFFA2A7B1),
                    width: 1.5,
                  ),
                ),
              ),
            ),
          ),
          // Label below
          if (widget.label != null) ...[
            SizedBox(height: widget.isSmall ? 5 : 8),
            Text(
              widget.label!,
              style: TextStyle(
                fontSize: 9,
                fontWeight: FontWeight.w500,
                letterSpacing: 2,
                color: BossColors.textPrimary,
              ),
            ),
          ],
        ],
      ),
    );
  }
}

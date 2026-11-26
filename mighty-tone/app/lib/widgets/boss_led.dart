import 'dart:math';
import 'package:flutter/material.dart';
import '../core/theme/boss_theme.dart';

/// LED indicator — matches the Boss AE .led CSS class.
///
/// On:  teal glow with shadow halo.
/// Off: dark grey with inset shadow.
/// Red variant for record indicators.
/// Optional animated pulse.
class BossLed extends StatefulWidget {
  const BossLed({
    super.key,
    this.isOn = false,
    this.isBig = false,
    this.isRed = false,
    this.pulse = false,
    this.size,
  });

  final bool isOn;
  final bool isBig;
  final bool isRed;
  final bool pulse;

  /// Override the default size (9 normal, 13 big).
  final double? size;

  @override
  State<BossLed> createState() => _BossLedState();
}

class _BossLedState extends State<BossLed> with SingleTickerProviderStateMixin {
  late final AnimationController _pulse;
  late final Animation<double> _opacity;

  @override
  void initState() {
    super.initState();
    _pulse = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 2500),
    );
    _opacity = Tween(begin: 1.0, end: 0.45).animate(
      CurvedAnimation(parent: _pulse, curve: Curves.easeInOut),
    );
    if (widget.pulse && widget.isOn) _pulse.repeat(reverse: true);
  }

  @override
  void didUpdateWidget(BossLed old) {
    super.didUpdateWidget(old);
    if (widget.pulse && widget.isOn) {
      if (!_pulse.isAnimating) _pulse.repeat(reverse: true);
    } else {
      _pulse.stop();
      _pulse.value = 0;
    }
  }

  @override
  void dispose() {
    _pulse.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final double d = widget.size ?? (widget.isBig ? 13.0 : 9.0);
    final Color color =
        widget.isRed ? BossColors.ledRed : BossColors.led;

    return AnimatedBuilder(
      animation: _opacity,
      builder: (_, __) {
        return Opacity(
          opacity: widget.pulse && widget.isOn ? _opacity.value : 1.0,
          child: Container(
            width: d,
            height: d,
            decoration: BoxDecoration(
              shape: BoxShape.circle,
              color: widget.isOn ? color : BossColors.ledOff,
              boxShadow: widget.isOn
                  ? [
                      BoxShadow(
                        color: color.withOpacity(0.75),
                        blurRadius: 8,
                      ),
                      BoxShadow(
                        color: color.withOpacity(0.3),
                        blurRadius: 16,
                      ),
                    ]
                  : [
                      const BoxShadow(
                        color: Color(0xFF15191F),
                        offset: Offset(1.5, 1.5),
                        blurRadius: 1,
                      ),
                    ],
            ),
          ),
        );
      },
    );
  }
}

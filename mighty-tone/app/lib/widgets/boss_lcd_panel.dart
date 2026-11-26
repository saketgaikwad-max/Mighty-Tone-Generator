import 'package:flutter/material.dart';
import '../core/theme/boss_theme.dart';

/// LCD display panel — dark inset container for bars, text, waveforms, etc.
///
/// Matches the `.lcd` CSS class: dark background, inset shadow, rounded corners.
class BossLcdPanel extends StatelessWidget {
  const BossLcdPanel({
    super.key,
    required this.child,
    this.padding = const EdgeInsets.all(10),
    this.borderRadius = 16.0,
  });

  final Widget child;
  final EdgeInsets padding;
  final double borderRadius;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: padding,
      decoration: BoxDecoration(
        color: BossColors.lcd,
        borderRadius: BorderRadius.circular(borderRadius),
        boxShadow: const [
          // Inset shadow — top inner
          BoxShadow(
            color: Color(0xCC000000),
            offset: Offset(0, 2),
            blurRadius: 8,
            blurStyle: BlurStyle.inner,
          ),
          // Outer subtle drop
          BoxShadow(
            color: Color(0x80000000),
            offset: Offset(0, 2),
            blurRadius: 6,
          ),
        ],
      ),
      child: child,
    );
  }
}

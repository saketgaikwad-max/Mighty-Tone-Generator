/// DSP segment — DaisySP overlay effects (placeholder, V2 feature).
///
/// Full content requires the DaisySP overlay flash protocol which is a V2
/// firmware + app feature. This stub shows the right structure.
library;

import 'package:flutter/material.dart';

import '../../core/theme/boss_theme.dart';

class DspSegment extends StatelessWidget {
  const DspSegment({super.key});

  @override
  Widget build(BuildContext context) {
    return const Center(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(Icons.memory_outlined, size: 32, color: BossColors.textDim),
          SizedBox(height: 14),
          Text(
            'DSP EFFECTS',
            style: TextStyle(
              fontSize: 13,
              fontWeight: FontWeight.w600,
              letterSpacing: 2.0,
              color: BossColors.textSecondary,
            ),
          ),
          SizedBox(height: 6),
          Text(
            'DAISYSP OVERLAY — COMING IN V2',
            style: TextStyle(
              fontSize: 9,
              letterSpacing: 1.4,
              color: BossColors.textDim,
            ),
          ),
        ],
      ),
    );
  }
}

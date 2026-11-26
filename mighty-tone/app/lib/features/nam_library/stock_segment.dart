/// STOCK segment — built-in NUX DSP effects (placeholder).
///
/// Full content can be loaded from knowledge/device/mighty-space.json
/// (29 amps, 34 cabs, all effects + byte offsets). Loading that static
/// catalog is a later sprint.
library;

import 'package:flutter/material.dart';

import '../../core/theme/boss_theme.dart';

class StockSegment extends StatelessWidget {
  const StockSegment({super.key});

  @override
  Widget build(BuildContext context) {
    return const Center(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(Icons.settings_input_component_outlined,
              size: 32, color: BossColors.textDim),
          SizedBox(height: 14),
          Text(
            'STOCK EFFECTS',
            style: TextStyle(
              fontSize: 13,
              fontWeight: FontWeight.w600,
              letterSpacing: 2.0,
              color: BossColors.textSecondary,
            ),
          ),
          SizedBox(height: 6),
          Text(
            'BUILT-IN NUX EFFECTS — CATALOG LOADING COMING SOON',
            textAlign: TextAlign.center,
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

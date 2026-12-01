import 'package:flutter/material.dart';

import '../core/state/amp_state.dart';
import '../core/theme/boss_theme.dart';

/// Small rounded pill showing the current [PatchState].
class PatchStatePill extends StatelessWidget {
  const PatchStatePill({super.key, required this.state});

  final PatchState state;

  static Color colorFor(PatchState state) => switch (state) {
        PatchState.stock        => BossColors.textSecondary,
        PatchState.modified     => BossColors.meterYellow,
        PatchState.unsaved      => BossColors.meterRed,
        PatchState.savedToAmp   => BossColors.statusGreen,
        PatchState.savedToPhone => BossColors.statusGreen,
      };

  @override
  Widget build(BuildContext context) {
    final color = colorFor(state);
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 3),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.14),
        borderRadius: BorderRadius.circular(10),
        border: Border.all(color: color.withValues(alpha: 0.7)),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          if (state == PatchState.unsaved) ...[
            Container(
              key: const ValueKey('patch-state-warning-dot'),
              width: 5,
              height: 5,
              decoration: BoxDecoration(color: color, shape: BoxShape.circle),
            ),
            const SizedBox(width: 5),
          ],
          Text(
            state.label,
            style: TextStyle(
              fontSize: 8,
              fontWeight: FontWeight.w600,
              letterSpacing: 1.4,
              color: color,
            ),
          ),
        ],
      ),
    );
  }
}

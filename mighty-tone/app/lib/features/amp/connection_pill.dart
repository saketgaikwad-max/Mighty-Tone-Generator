import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/state/connection_state.dart' as conn;
import '../../core/theme/boss_theme.dart';

/// Subtle status pill displayed below the AMP screen title bar.
///
/// 32 px tall, pill-shaped, horizontally centred.
///
/// | Status         | Dot colour          | Label                          |
/// |----------------|---------------------|--------------------------------|
/// | scanning       | blue (pulsing)      | Scanning for amp…              |
/// | connecting     | amber               | Connecting…                    |
/// | connected      | teal                | device name or NUX Mighty Space|
/// | scanTimeout    | grey                | Amp not found — tap to scan    |
/// | disconnected   | grey                | Tap to scan for amp            |
/// | error          | red                 | BLE error — tap to retry       |
///
/// Tapping when disconnected / scanTimeout / error restarts the BLE scan.
class ConnectionPill extends ConsumerWidget {
  const ConnectionPill({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final connState = ref.watch(conn.connectionProvider);
    final status = connState.status;

    // Allow tap to restart scan when not busy / connected.
    final canTap = !status.isBusy && !status.isConnected;

    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 6),
      child: GestureDetector(
        onTap: canTap
            ? () => ref.read(conn.connectionProvider.notifier).startScan()
            : null,
        child: Center(
          child: _AnimatedPill(
            status: status,
            deviceName: connState.deviceName,
          ),
        ),
      ),
    );
  }
}

// ---------------------------------------------------------------------------
// Animated pill — stateful to own the pulse AnimationController.
// ---------------------------------------------------------------------------

class _AnimatedPill extends StatefulWidget {
  const _AnimatedPill({required this.status, this.deviceName});
  final conn.ConnectionStatus status;
  final String? deviceName;

  @override
  State<_AnimatedPill> createState() => _AnimatedPillState();
}

class _AnimatedPillState extends State<_AnimatedPill>
    with SingleTickerProviderStateMixin {
  late final AnimationController _pulseCtrl;
  late final Animation<double> _pulseAnim;

  @override
  void initState() {
    super.initState();
    _pulseCtrl = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 900),
    )..repeat(reverse: true);
    _pulseAnim = Tween<double>(begin: 0.3, end: 1.0).animate(
      CurvedAnimation(parent: _pulseCtrl, curve: Curves.easeInOut),
    );
  }

  @override
  void dispose() {
    _pulseCtrl.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final (:dotColor, :textColor, :label) = _pillProps;
    final isPulsing = widget.status == conn.ConnectionStatus.scanning;

    return Container(
      height: 32,
      padding: const EdgeInsets.symmetric(horizontal: 14),
      decoration: BoxDecoration(
        color: BossColors.recess,
        borderRadius: BorderRadius.circular(16),
        border: Border.all(
          color: dotColor.withOpacity(0.35),
          width: 1,
        ),
        boxShadow: [
          BoxShadow(
            color: Colors.black.withOpacity(0.3),
            blurRadius: 4,
          ),
        ],
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          // Status dot — pulses during scanning.
          AnimatedBuilder(
            animation: _pulseAnim,
            builder: (_, __) => Container(
              width: 8,
              height: 8,
              decoration: BoxDecoration(
                shape: BoxShape.circle,
                color: dotColor
                    .withOpacity(isPulsing ? _pulseAnim.value : 1.0),
                boxShadow: [
                  BoxShadow(
                    color: dotColor.withOpacity(0.45),
                    blurRadius: 6,
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(width: 8),
          Text(
            label,
            style: TextStyle(
              fontSize: 11,
              fontWeight: FontWeight.w500,
              letterSpacing: 0.4,
              color: textColor,
            ),
          ),
        ],
      ),
    );
  }

  ({Color dotColor, Color textColor, String label}) get _pillProps {
    return switch (widget.status) {
      conn.ConnectionStatus.scanning => (
          dotColor: BossColors.glowBlue,
          textColor: BossColors.textSecondary,
          label: 'Scanning for amp...',
        ),
      conn.ConnectionStatus.connecting => (
          dotColor: BossColors.bankOrange,
          textColor: BossColors.bankOrange,
          label: 'Connecting...',
        ),
      conn.ConnectionStatus.connected => (
          dotColor: BossColors.led,
          textColor: BossColors.led,
          label: widget.deviceName ?? 'NUX Mighty Space',
        ),
      conn.ConnectionStatus.scanTimeout => (
          dotColor: BossColors.chromeDark,
          textColor: BossColors.textDim,
          label: 'Amp not found — tap to scan',
        ),
      conn.ConnectionStatus.disconnected => (
          dotColor: BossColors.chromeDark,
          textColor: BossColors.textDim,
          label: 'Tap to scan for amp',
        ),
      conn.ConnectionStatus.error => (
          dotColor: BossColors.ledRed,
          textColor: BossColors.ledRed,
          label: 'BLE error — tap to retry',
        ),
    };
  }
}

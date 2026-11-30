import 'dart:async';
import 'dart:ui';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/state/connection_state.dart' as conn;
import '../../core/theme/boss_theme.dart';

/// Full-screen overlay shown while the app is connecting to the amp.
///
/// Presented via a [Stack] in [AmpScreen] — NOT a modal — so the background
/// content is visible and blurred behind it.
///
/// Animation: 5 steps × 400 ms = 2 s total.  After step 5 completes:
///   • If still [ConnectionStatus.connecting], calls [onConnected()] with mock
///     data to advance the state (simulated NP handshake).
///   • If status has already changed (connected / error), does nothing.
class ConnectionProgressOverlay extends ConsumerStatefulWidget {
  const ConnectionProgressOverlay({super.key});

  @override
  ConsumerState<ConnectionProgressOverlay> createState() =>
      _ConnectionProgressOverlayState();
}

class _ConnectionProgressOverlayState
    extends ConsumerState<ConnectionProgressOverlay>
    with SingleTickerProviderStateMixin {
  // ── Step progression ─────────────────────────────────────────────────────

  static const _steps = [
    'Discovering amp...',
    'Establishing BLE link...',
    'Reading amp state...',
    'Loading presets...',
    'Ready!',
  ];

  static const _stepDuration = Duration(milliseconds: 400);

  int _currentStep = 0;
  Timer? _stepTimer;

  // ── Progress bar animation ───────────────────────────────────────────────

  late final AnimationController _progressCtrl;
  late final Animation<double> _progressAnim;

  @override
  void initState() {
    super.initState();

    _progressCtrl = AnimationController(
      vsync: this,
      // 5 steps × 400 ms = 2 000 ms total (keep in sync with _stepDuration).
      duration: const Duration(milliseconds: 2000),
    );
    _progressAnim = Tween<double>(begin: 0.0, end: 1.0).animate(
      CurvedAnimation(parent: _progressCtrl, curve: Curves.easeInOut),
    );
    _progressCtrl.forward();

    _startStepper();
  }

  void _startStepper() {
    _stepTimer = Timer.periodic(_stepDuration, (timer) {
      if (!mounted) {
        timer.cancel();
        return;
      }

      if (_currentStep < _steps.length - 1) {
        setState(() => _currentStep++);
      } else {
        // All steps done.
        timer.cancel();
        final status = ref.read(conn.connectionProvider).status;
        if (status == conn.ConnectionStatus.connecting) {
          // BLE connect hasn't resolved yet — force connected with mock data.
          ref.read(conn.connectionProvider.notifier).onConnected(
            firmwareVersion: 'r9',
            batteryLevel: 85,
            isNamFirmware: true,
          );
        }
        // If already connected / error, the parent Stack removes us.
      }
    });
  }

  @override
  void dispose() {
    _stepTimer?.cancel();
    _progressCtrl.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Material(
      color: Colors.transparent,
      child: BackdropFilter(
        filter: ImageFilter.blur(sigmaX: 12, sigmaY: 12),
        child: Container(
          color: Colors.black.withOpacity(0.65),
          alignment: Alignment.center,
          child: _buildCard(),
        ),
      ),
    );
  }

  Widget _buildCard() {
    final stepFrac = (_currentStep + 1) / _steps.length;
    final stepLabel = _steps[_currentStep];
    final isDone = _currentStep == _steps.length - 1;

    return Container(
      width: 300,
      padding: const EdgeInsets.symmetric(horizontal: 28, vertical: 32),
      decoration: BoxDecoration(
        color: BossColors.surfaceDarker,
        borderRadius: BorderRadius.circular(20),
        border: Border.all(
          color: BossColors.subtleBorder,
          width: 1.5,
        ),
        boxShadow: [
          BoxShadow(
            color: Colors.black.withOpacity(0.6),
            blurRadius: 32,
            offset: const Offset(0, 8),
          ),
          BoxShadow(
            color: BossColors.led.withOpacity(0.07),
            blurRadius: 40,
          ),
        ],
      ),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          // ── Amp icon ────────────────────────────────────────────────────
          _AmpIcon(isReady: isDone),
          const SizedBox(height: 20),
          // ── Title ───────────────────────────────────────────────────────
          const Text(
            'Connecting to NUX Mighty Space',
            textAlign: TextAlign.center,
            style: TextStyle(
              fontSize: 15,
              fontWeight: FontWeight.w600,
              letterSpacing: 0.5,
              color: BossColors.textPrimary,
            ),
          ),
          const SizedBox(height: 20),
          // ── Progress bar ────────────────────────────────────────────────
          AnimatedBuilder(
            animation: _progressAnim,
            builder: (_, __) => _TealProgressBar(value: stepFrac),
          ),
          const SizedBox(height: 14),
          // ── Step label ──────────────────────────────────────────────────
          AnimatedSwitcher(
            duration: const Duration(milliseconds: 200),
            child: Text(
              stepLabel,
              key: ValueKey<int>(_currentStep),
              textAlign: TextAlign.center,
              style: TextStyle(
                fontSize: 11,
                letterSpacing: 1.2,
                color: isDone ? BossColors.led : BossColors.textSecondary,
                fontWeight:
                    isDone ? FontWeight.w600 : FontWeight.w400,
              ),
            ),
          ),
        ],
      ),
    );
  }
}

// ---------------------------------------------------------------------------
// Teal progress bar
// ---------------------------------------------------------------------------

class _TealProgressBar extends StatelessWidget {
  const _TealProgressBar({required this.value});
  final double value;

  @override
  Widget build(BuildContext context) {
    return ClipRRect(
      borderRadius: BorderRadius.circular(4),
      child: LinearProgressIndicator(
        value: value,
        minHeight: 6,
        backgroundColor: BossColors.track,
        valueColor: const AlwaysStoppedAnimation<Color>(BossColors.led),
      ),
    );
  }
}

// ---------------------------------------------------------------------------
// Amp icon — simple custom-painted amplifier silhouette
// ---------------------------------------------------------------------------

class _AmpIcon extends StatelessWidget {
  const _AmpIcon({required this.isReady});
  final bool isReady;

  @override
  Widget build(BuildContext context) {
    return AnimatedContainer(
      duration: const Duration(milliseconds: 300),
      width: 64,
      height: 64,
      decoration: BoxDecoration(
        color: isReady
            ? BossColors.led.withOpacity(0.15)
            : BossColors.surface.withOpacity(0.5),
        borderRadius: BorderRadius.circular(16),
        border: Border.all(
          color: isReady
              ? BossColors.led.withOpacity(0.6)
              : BossColors.outline,
          width: 1.5,
        ),
        boxShadow: isReady
            ? [
                BoxShadow(
                  color: BossColors.led.withOpacity(0.3),
                  blurRadius: 16,
                ),
              ]
            : [],
      ),
      child: Center(
        child: CustomPaint(
          size: const Size(40, 36),
          painter: _AmpSilhouettePainter(
            color: isReady ? BossColors.led : BossColors.textDim,
          ),
        ),
      ),
    );
  }
}

class _AmpSilhouettePainter extends CustomPainter {
  const _AmpSilhouettePainter({required this.color});
  final Color color;

  @override
  void paint(Canvas canvas, Size size) {
    final paint = Paint()
      ..color = color
      ..style = PaintingStyle.stroke
      ..strokeWidth = 1.5
      ..strokeCap = StrokeCap.round;

    // Amp body rectangle
    final bodyRect = Rect.fromLTWH(2, 8, size.width - 4, size.height - 10);
    canvas.drawRRect(
      RRect.fromRectAndRadius(bodyRect, const Radius.circular(3)),
      paint,
    );

    // Handle bar on top
    final handlePaint = Paint()
      ..color = color
      ..style = PaintingStyle.stroke
      ..strokeWidth = 2
      ..strokeCap = StrokeCap.round;
    canvas.drawLine(
      Offset(size.width * 0.3, 8),
      Offset(size.width * 0.3, 2),
      handlePaint,
    );
    canvas.drawLine(
      Offset(size.width * 0.3, 2),
      Offset(size.width * 0.7, 2),
      handlePaint,
    );
    canvas.drawLine(
      Offset(size.width * 0.7, 2),
      Offset(size.width * 0.7, 8),
      handlePaint,
    );

    // Speaker cone (circle in lower half)
    final spk = Offset(size.width / 2, bodyRect.top + bodyRect.height * 0.6);
    final r = size.height * 0.22;
    canvas.drawCircle(spk, r, paint);
    canvas.drawCircle(spk, r * 0.5,
        Paint()
          ..color = color
          ..style = PaintingStyle.fill);

    // Control knobs (3 dots in upper quarter of amp)
    final kY = bodyRect.top + bodyRect.height * 0.22;
    for (final kX in [
      size.width * 0.2,
      size.width * 0.5,
      size.width * 0.8,
    ]) {
      canvas.drawCircle(
        Offset(kX, kY),
        2.5,
        Paint()
          ..color = color
          ..style = PaintingStyle.fill,
      );
    }
  }

  @override
  bool shouldRepaint(_AmpSilhouettePainter old) => old.color != color;
}

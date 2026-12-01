import 'package:flutter_riverpod/flutter_riverpod.dart';

/// Output / CPU levels shown by the AMP screen meters, all 0.0–1.0.
///
/// Mock values until the NP page 8 reader is wired over BLE.
class MeterLevels {
  const MeterLevels({
    required this.output,
    required this.cpu,
    required this.slotCpu,
    required this.bankPeaks,
  });

  const MeterLevels.mock()
      : output = 0.4,
        cpu = 0.3,
        slotCpu = const [
          0.02, 0.04, 0.05, 0.55, 0.06, 0.02, 0.05, 0.06, 0.08, 0.05, 0.01,
        ],
        bankPeaks = const [0.4, 0.7, 0.5, 0.6, 0.3, 0.8, 0.5];

  final double output;

  /// Total DSP load.
  final double cpu;

  /// Per-chain-slot share of [cpu], indexed like `SignalChain.slots`.
  final List<double> slotCpu;

  /// Last measured peak output per bank slot (0–6).
  final List<double> bankPeaks;

  static const double cpuHighThreshold = 0.85;

  bool get isCpuHigh => cpu > cpuHighThreshold;

  /// Chain slot index with the highest CPU share, or -1 when unknown.
  int get hottestSlot {
    var best = -1;
    var bestValue = -1.0;
    for (var i = 0; i < slotCpu.length; i++) {
      if (slotCpu[i] > bestValue) {
        best = i;
        bestValue = slotCpu[i];
      }
    }
    return best;
  }
}

final meterLevelsProvider = Provider<MeterLevels>(
  (ref) => const MeterLevels.mock(),
);

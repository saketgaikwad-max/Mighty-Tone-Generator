import 'dart:math';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/theme/boss_theme.dart';
import '../../widgets/boss_module.dart';
import '../../widgets/boss_switcher.dart';
import '../../widgets/boss_seven_segment.dart';
import '../../widgets/boss_lcd_panel.dart';
import '../../widgets/boss_fader.dart';
import '../../widgets/boss_footswitch.dart';
import '../../widgets/boss_stomp_pad.dart';
import '../../widgets/boss_led.dart';
import '../../widgets/boss_action_button.dart';

class DrumsScreen extends ConsumerStatefulWidget {
  const DrumsScreen({super.key});

  @override
  ConsumerState<DrumsScreen> createState() => _DrumsScreenState();
}

class _DrumsScreenState extends ConsumerState<DrumsScreen> {
  int _modeIndex = 0; // 0 = Drums, 1 = Metronome, 2 = Looper only
  int _bpm = 120;

  // Drum machine state
  int _styleIndex = 0;
  double _drumVolume = 75;
  double _drumBass = 60;
  double _drumMid = 50;
  double _drumTreble = 55;

  // Metronome state
  bool _clickOn = true;
  int _beatCount = 0; // index into [1,2,3,4]
  double _clickVolume = 70;

  // Looper state
  bool _loopPlaying = true;
  double _loopVolume = 80;

  static const _drumStyles = [
    'ROCK BEAT 1',
    'ROCK BEAT 2',
    'FUNK 1',
    'SHUFFLE',
    'BALLAD',
    'METAL 1',
  ];

  @override
  Widget build(BuildContext context) {
    return SingleChildScrollView(
      padding: const EdgeInsets.symmetric(horizontal: 12),
      child: Column(
        children: [
          const SizedBox(height: 12),
          // Mode switcher + BPM section
          _buildModeAndBpmModule(),
          const SizedBox(height: 12),
          // Drum Machine module (shown when Drums mode)
          if (_modeIndex == 0) ...[
            _buildDrumMachineModule(),
            const SizedBox(height: 12),
          ],
          // Metronome module (shown when Metronome mode)
          if (_modeIndex == 1) ...[
            _buildMetronomeModule(),
            const SizedBox(height: 12),
          ],
          // Looper module (always visible)
          _buildLooperModule(),
          const SizedBox(height: 12),
        ],
      ),
    );
  }

  Widget _buildModeAndBpmModule() {
    return BossModule(
      child: Column(
        children: [
          // Mode switcher
          BossSwitcher(
            options: const ['Drums', 'Metronome', 'Looper only'],
            selectedIndex: _modeIndex,
            onChanged: (i) => setState(() => _modeIndex = i),
            isBoxStyle: true,
          ),
          const SizedBox(height: 18),
          // BPM display + knob placeholder
          Row(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              // Seven-segment BPM display
              Column(
                children: [
                  BossSevenSegment(
                    text: _bpm.toString().padLeft(3),
                  ),
                  const SizedBox(height: 8),
                  const Text(
                    'TEMPO · BPM',
                    style: TextStyle(
                      fontSize: 9,
                      fontWeight: FontWeight.w600,
                      letterSpacing: 1.4,
                      color: BossColors.textPrimary,
                    ),
                  ),
                ],
              ),
              const SizedBox(width: 18),
              // Knob placeholder (circular gradient container)
              Column(
                children: [
                  Container(
                    width: 96,
                    height: 96,
                    decoration: BoxDecoration(
                      shape: BoxShape.circle,
                      gradient: RadialGradient(
                        center: const Alignment(-0.3, -0.35),
                        radius: 0.85,
                        colors: [
                          BossColors.chromeLight,
                          BossColors.chromeMid,
                          BossColors.chromeDark,
                          const Color(0xFF484848),
                        ],
                        stops: const [0.0, 0.3, 0.65, 1.0],
                      ),
                      boxShadow: [
                        BoxShadow(
                          color: Colors.black.withOpacity(0.5),
                          offset: const Offset(0, 4),
                          blurRadius: 12,
                        ),
                      ],
                    ),
                    child: Center(
                      child: Container(
                        width: 6,
                        height: 14,
                        decoration: BoxDecoration(
                          color: BossColors.textPrimary,
                          borderRadius: BorderRadius.circular(3),
                        ),
                      ),
                    ),
                  ),
                  const SizedBox(height: 8),
                  const Text(
                    'VALUE',
                    style: TextStyle(
                      fontSize: 9,
                      fontWeight: FontWeight.w600,
                      letterSpacing: 1.4,
                      color: BossColors.textPrimary,
                    ),
                  ),
                ],
              ),
            ],
          ),
          const SizedBox(height: 16),
          // Tempo buttons row
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              _tempoPill('−5', () => _adjustBpm(-5), small: true),
              _tempoPill('−1', () => _adjustBpm(-1), small: true),
              _tempoPill('TAP', () {/* TODO: tap tempo */}, small: false),
              _tempoPill('+1', () => _adjustBpm(1), small: true),
              _tempoPill('+5', () => _adjustBpm(5), small: true),
            ],
          ),
        ],
      ),
    );
  }

  Widget _tempoPill(String label, VoidCallback onTap, {required bool small}) {
    return BossActionButton(
      label: label,
      onTap: onTap,
    );
  }

  void _adjustBpm(int delta) {
    setState(() {
      _bpm = (_bpm + delta).clamp(40, 300);
    });
  }

  Widget _buildDrumMachineModule() {
    return BossModule(
      title: 'Drum Machine',
      kicker: 'Groove\nstyle',
      child: Column(
        children: [
          // Style navigator LCD
          BossLcdPanel(
            padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
            child: Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                GestureDetector(
                  onTap: () {
                    setState(() {
                      _styleIndex = (_styleIndex - 1) % _drumStyles.length;
                      if (_styleIndex < 0) {
                        _styleIndex = _drumStyles.length - 1;
                      }
                    });
                  },
                  child: const Text(
                    '◀',
                    style: TextStyle(
                      fontFamily: 'ShareTechMono',
                      fontSize: 20,
                      color: BossColors.segLit,
                    ),
                  ),
                ),
                Expanded(
                  child: Column(
                    children: [
                      Text(
                        _drumStyles[_styleIndex],
                        textAlign: TextAlign.center,
                        style: const TextStyle(
                          fontFamily: 'ShareTechMono',
                          fontSize: 14,
                          color: BossColors.segLit,
                          letterSpacing: 0.5,
                        ),
                      ),
                      const SizedBox(height: 2),
                      Text(
                        '4/4 · STANDARD KIT',
                        textAlign: TextAlign.center,
                        style: TextStyle(
                          fontFamily: 'ShareTechMono',
                          fontSize: 10,
                          color: BossColors.segLit.withOpacity(0.6),
                        ),
                      ),
                    ],
                  ),
                ),
                GestureDetector(
                  onTap: () {
                    setState(() {
                      _styleIndex = (_styleIndex + 1) % _drumStyles.length;
                    });
                  },
                  child: const Text(
                    '▶',
                    style: TextStyle(
                      fontFamily: 'ShareTechMono',
                      fontSize: 20,
                      color: BossColors.segLit,
                    ),
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(height: 12),
          // Faders
          BossFader(
            label: 'Volume',
            value: _drumVolume,
            onChanged: (v) => setState(() => _drumVolume = v),
          ),
          const SizedBox(height: 4),
          BossFader(
            label: 'Bass',
            value: _drumBass,
            onChanged: (v) => setState(() => _drumBass = v),
          ),
          const SizedBox(height: 4),
          BossFader(
            label: 'Mid',
            value: _drumMid,
            onChanged: (v) => setState(() => _drumMid = v),
          ),
          const SizedBox(height: 4),
          BossFader(
            label: 'Treble',
            value: _drumTreble,
            onChanged: (v) => setState(() => _drumTreble = v),
          ),
        ],
      ),
    );
  }

  Widget _buildMetronomeModule() {
    return BossModule(
      title: 'Metronome',
      kicker: 'Click\n4/4',
      child: Column(
        children: [
          Row(
            children: [
              // Click footswitch
              BossFootswitch(
                isOn: _clickOn,
                onToggle: () => setState(() => _clickOn = !_clickOn),
                label: 'Click',
              ),
              const SizedBox(width: 18),
              // Beat selector switcher
              Expanded(
                child: BossSwitcher(
                  options: const ['1', '2', '3', '4'],
                  selectedIndex: _beatCount,
                  onChanged: (i) => setState(() => _beatCount = i),
                ),
              ),
            ],
          ),
          const SizedBox(height: 10),
          // Click Volume fader
          BossFader(
            label: 'Click Vol',
            value: _clickVolume,
            onChanged: (v) => setState(() => _clickVolume = v),
          ),
        ],
      ),
    );
  }

  Widget _buildLooperModule() {
    return BossModule(
      title: 'Looper',
      trailing: const Text(
        '0:12 / 0:30',
        style: TextStyle(
          fontFamily: 'ShareTechMono',
          fontSize: 12,
          color: BossColors.segLit,
        ),
      ),
      child: Column(
        children: [
          // Waveform LCD
          BossLcdPanel(
            child: SizedBox(
              height: 70,
              child: Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                crossAxisAlignment: CrossAxisAlignment.end,
                children: List.generate(56, (i) {
                  final h = (sin(i * 0.45) * 0.6 + sin(i * 1.7) * 0.3).abs();
                  final heightFrac = (h * 100 + 8).clamp(0.0, 100.0) / 100;
                  final lit = i < 23;
                  return Expanded(
                    child: Container(
                      margin: const EdgeInsets.symmetric(horizontal: 0.3),
                      height: 70 * heightFrac,
                      decoration: BoxDecoration(
                        color: lit ? BossColors.lcdLit : BossColors.lcdDim,
                        borderRadius: BorderRadius.circular(2),
                      ),
                    ),
                  );
                }),
              ),
            ),
          ),
          const SizedBox(height: 16),
          // Transport: 3 stomp pads
          Row(
            crossAxisAlignment: CrossAxisAlignment.end,
            children: [
              // Rec pad
              Expanded(
                child: Column(
                  children: [
                    BossStompPad(
                      isActive: false,
                      height: 118,
                      onTap: () {},
                    ),
                    const SizedBox(height: 8),
                    Row(
                      mainAxisAlignment: MainAxisAlignment.center,
                      children: const [
                        BossLed(isRed: true, isOn: false, size: 7),
                        SizedBox(width: 5),
                        Text(
                          'REC',
                          style: TextStyle(
                            fontSize: 9,
                            fontWeight: FontWeight.w600,
                            letterSpacing: 1.4,
                            color: BossColors.textPrimary,
                          ),
                        ),
                      ],
                    ),
                  ],
                ),
              ),
              const SizedBox(width: 14),
              // Play/Dub pad
              Expanded(
                flex: 2,
                child: Column(
                  children: [
                    BossStompPad(
                      isActive: _loopPlaying,
                      height: 118,
                      onTap: () =>
                          setState(() => _loopPlaying = !_loopPlaying),
                    ),
                    const SizedBox(height: 8),
                    const Text(
                      'PLAY / DUB',
                      style: TextStyle(
                        fontSize: 9,
                        fontWeight: FontWeight.w600,
                        letterSpacing: 1.4,
                        color: BossColors.textPrimary,
                      ),
                    ),
                  ],
                ),
              ),
              const SizedBox(width: 14),
              // Undo pad
              Expanded(
                child: Column(
                  children: [
                    BossStompPad(
                      isActive: false,
                      height: 118,
                      onTap: () {},
                    ),
                    const SizedBox(height: 8),
                    const Text(
                      'UNDO',
                      style: TextStyle(
                        fontSize: 9,
                        fontWeight: FontWeight.w600,
                        letterSpacing: 1.4,
                        color: BossColors.textPrimary,
                      ),
                    ),
                  ],
                ),
              ),
            ],
          ),
          const SizedBox(height: 8),
          // Transport line
          Row(
            children: [
              Expanded(
                child: Container(
                  height: 8,
                  decoration: const BoxDecoration(
                    border: Border(
                      bottom: BorderSide(
                        color: BossColors.textSecondary,
                        width: 2,
                      ),
                      right: BorderSide(
                        color: BossColors.textSecondary,
                        width: 2,
                      ),
                    ),
                  ),
                ),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: Container(
                  height: 8,
                  decoration: const BoxDecoration(
                    border: Border(
                      bottom: BorderSide(
                        color: BossColors.textSecondary,
                        width: 2,
                      ),
                      left: BorderSide(
                        color: BossColors.textSecondary,
                        width: 2,
                      ),
                    ),
                  ),
                ),
              ),
            ],
          ),
          const SizedBox(height: 10),
          // Loop Volume fader
          BossFader(
            label: 'Loop Vol',
            value: _loopVolume,
            onChanged: (v) => setState(() => _loopVolume = v),
          ),
        ],
      ),
    );
  }
}

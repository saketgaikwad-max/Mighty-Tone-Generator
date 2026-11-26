import 'package:flutter/material.dart';
import '../core/theme/boss_theme.dart';
import 'boss_led.dart';

/// Channel/mode switcher panel — matches `.switcher` and `.sw-box` CSS.
///
/// Dark recessed panel with a row of option buttons.
/// Active button: lighter background, white text, bright border, LED on.
/// Inactive: dark, dim text, LED off.
/// Supports single-select inline (sw-opt) and boss sw-box style (bigger).
class BossSwitcher extends StatelessWidget {
  const BossSwitcher({
    super.key,
    required this.options,
    required this.selectedIndex,
    required this.onChanged,
    this.label,
    this.hint,
    this.isBoxStyle = false,
  });

  /// The list of option labels.
  final List<String> options;

  /// Currently selected index.
  final int selectedIndex;

  /// Called when user taps a different option.
  final ValueChanged<int> onChanged;

  /// Optional label on the left side.
  final String? label;

  /// Optional hint text below the label.
  final String? hint;

  /// Use the sw-box style (bigger, icon-friendly cards) instead of inline.
  final bool isBoxStyle;

  @override
  Widget build(BuildContext context) {
    if (isBoxStyle) return _buildBoxStyle(context);
    return _buildInlineStyle(context);
  }

  Widget _buildInlineStyle(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 8),
      decoration: BoxDecoration(
        color: BossColors.recess,
        border: Border.all(color: BossColors.subtleBorder),
        borderRadius: BorderRadius.circular(16),
        boxShadow: const [
          BoxShadow(
            color: Color(0x80000000),
            offset: Offset(0, 2),
            blurRadius: 6,
            blurStyle: BlurStyle.inner,
          ),
        ],
      ),
      child: Row(
        children: [
          if (label != null)
            Padding(
              padding: const EdgeInsets.only(right: 10),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                mainAxisSize: MainAxisSize.min,
                children: [
                  Text(
                    label!,
                    style: const TextStyle(
                      fontSize: 9,
                      fontWeight: FontWeight.w600,
                      letterSpacing: 1.4,
                      color: BossColors.textPrimary,
                    ),
                  ),
                  if (hint != null)
                    Padding(
                      padding: const EdgeInsets.only(top: 3),
                      child: Text(
                        hint!,
                        style: const TextStyle(
                          fontSize: 7.5,
                          letterSpacing: 0.3,
                          color: BossColors.textPrimary,
                        ),
                      ),
                    ),
                ],
              ),
            ),
          ...List.generate(options.length, (i) {
            final isActive = i == selectedIndex;
            return Expanded(
              child: Padding(
                padding: EdgeInsets.only(left: i > 0 ? 5 : 0),
                child: GestureDetector(
                  onTap: () => onChanged(i),
                  child: AnimatedContainer(
                    duration: const Duration(milliseconds: 150),
                    padding:
                        const EdgeInsets.symmetric(horizontal: 8, vertical: 5),
                    decoration: BoxDecoration(
                      color: isActive ? BossColors.bossBtn : BossColors.recess,
                      border: Border.all(
                        color: isActive
                            ? BossColors.bossBtnBorder
                            : BossColors.subtleBorder,
                      ),
                      borderRadius: BorderRadius.circular(8),
                    ),
                    child: Column(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Text(
                          options[i],
                          style: TextStyle(
                            fontSize: 9,
                            fontWeight: FontWeight.w600,
                            letterSpacing: 1.4,
                            color: isActive
                                ? BossColors.textPrimary
                                : BossColors.textDim,
                          ),
                          textAlign: TextAlign.center,
                        ),
                        const SizedBox(height: 5),
                        BossLed(isOn: isActive),
                      ],
                    ),
                  ),
                ),
              ),
            );
          }),
        ],
      ),
    );
  }

  Widget _buildBoxStyle(BuildContext context) {
    return Row(
      children: List.generate(options.length, (i) {
        final isActive = i == selectedIndex;
        return Expanded(
          child: Padding(
            padding: EdgeInsets.only(left: i > 0 ? 8 : 0),
            child: GestureDetector(
              onTap: () => onChanged(i),
              child: AnimatedContainer(
                duration: const Duration(milliseconds: 150),
                padding:
                    const EdgeInsets.symmetric(horizontal: 10, vertical: 8),
                constraints: const BoxConstraints(minHeight: 44),
                decoration: BoxDecoration(
                  color: isActive ? BossColors.bossBtn : BossColors.recess,
                  border: Border.all(
                    color: isActive
                        ? BossColors.bossBtnBorder
                        : BossColors.subtleBorder,
                  ),
                  borderRadius: BorderRadius.circular(10),
                  boxShadow: [
                    BoxShadow(
                      color: Colors.black.withOpacity(0.4),
                      offset: const Offset(0, 2),
                      blurRadius: 4,
                    ),
                  ],
                ),
                child: Column(
                  mainAxisAlignment: MainAxisAlignment.center,
                  children: [
                    Text(
                      options[i],
                      style: TextStyle(
                        fontSize: 9,
                        letterSpacing: 1.2,
                        color: isActive
                            ? BossColors.textPrimary
                            : BossColors.textSecondary,
                      ),
                      textAlign: TextAlign.center,
                    ),
                    const SizedBox(height: 6),
                    BossLed(isOn: isActive),
                  ],
                ),
              ),
            ),
          ),
        );
      }),
    );
  }
}

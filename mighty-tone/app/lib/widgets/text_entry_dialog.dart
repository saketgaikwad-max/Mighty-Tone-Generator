import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../core/theme/boss_theme.dart';

/// Shows an [AlertDialog] with a single pre-filled [TextField].
///
/// Resolves to the entered text on confirm, or null on cancel.
Future<String?> showTextEntryDialog(
  BuildContext context, {
  required String title,
  required String initialValue,
  String confirmLabel = 'OK',
  TextInputType? keyboardType,
  List<TextInputFormatter>? inputFormatters,
  int? maxLength,
  String? helperText,
}) {
  return showDialog<String>(
    context: context,
    builder: (_) => _TextEntryDialog(
      title: title,
      initialValue: initialValue,
      confirmLabel: confirmLabel,
      keyboardType: keyboardType,
      inputFormatters: inputFormatters,
      maxLength: maxLength,
      helperText: helperText,
    ),
  );
}

class _TextEntryDialog extends StatefulWidget {
  const _TextEntryDialog({
    required this.title,
    required this.initialValue,
    required this.confirmLabel,
    this.keyboardType,
    this.inputFormatters,
    this.maxLength,
    this.helperText,
  });

  final String title;
  final String initialValue;
  final String confirmLabel;
  final TextInputType? keyboardType;
  final List<TextInputFormatter>? inputFormatters;
  final int? maxLength;
  final String? helperText;

  @override
  State<_TextEntryDialog> createState() => _TextEntryDialogState();
}

class _TextEntryDialogState extends State<_TextEntryDialog> {
  late final TextEditingController _controller = TextEditingController(
    text: widget.initialValue,
  )..selection = TextSelection(
      baseOffset: 0,
      extentOffset: widget.initialValue.length,
    );

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  void _submit() => Navigator.pop(context, _controller.text);

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      backgroundColor: BossColors.surfaceDark,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(16),
        side: const BorderSide(color: BossColors.outline),
      ),
      title: Text(
        widget.title,
        style: const TextStyle(
          fontSize: 15,
          fontWeight: FontWeight.w500,
          letterSpacing: 1,
          color: BossColors.textPrimary,
        ),
      ),
      content: TextField(
        controller: _controller,
        autofocus: true,
        keyboardType: widget.keyboardType,
        inputFormatters: widget.inputFormatters,
        maxLength: widget.maxLength,
        style: const TextStyle(color: BossColors.textPrimary),
        decoration: InputDecoration(helperText: widget.helperText),
        onSubmitted: (_) => _submit(),
      ),
      actions: [
        TextButton(
          onPressed: () => Navigator.pop(context),
          child: const Text(
            'Cancel',
            style: TextStyle(color: BossColors.textSecondary),
          ),
        ),
        TextButton(
          onPressed: _submit,
          child: Text(
            widget.confirmLabel,
            style: const TextStyle(color: BossColors.led),
          ),
        ),
      ],
    );
  }
}

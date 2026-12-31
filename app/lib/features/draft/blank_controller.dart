import 'package:material_ui/material_ui.dart';

/// A text field that highlights the `[blank]` parts still to be filled in.
class BlankController extends TextEditingController {
  static final _blank = RegExp(r'\[blank\]', caseSensitive: false);

  int get blanks => _blank.allMatches(text).length;

  @override
  TextSpan buildTextSpan({
    required BuildContext context,
    TextStyle? style,
    required bool withComposing,
  }) {
    final colors = Theme.of(context).colorScheme;
    final highlight = TextStyle(
      backgroundColor: colors.primaryContainer,
      color: colors.onPrimaryContainer,
      fontWeight: FontWeight.w700,
    );
    final parts = <TextSpan>[];
    text.splitMapJoin(
      _blank,
      onMatch: (match) {
        parts.add(TextSpan(text: match[0], style: highlight));
        return '';
      },
      onNonMatch: (rest) {
        parts.add(TextSpan(text: rest));
        return '';
      },
    );
    return TextSpan(style: style, children: parts);
  }
}

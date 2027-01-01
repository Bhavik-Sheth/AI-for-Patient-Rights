import 'package:material_ui/material_ui.dart';

import '../../data/events.dart';
import '../../l10n/app_localizations.dart';

/// The agent's follow-up questions as one form. It keeps what was picked and
/// typed, so it can be sent again if the turn does not get through.
class QuestionForm extends StatefulWidget {
  const QuestionForm({
    super.key,
    required this.questions,
    required this.language,
    required this.busy,
    required this.onSubmit,
  });

  final List<Question> questions;
  final String language;
  final bool busy;

  /// [facts] go into the case. [message] holds the answers no fact can.
  final void Function(Map<String, String> facts, String? message) onSubmit;

  @override
  State<QuestionForm> createState() => _QuestionFormState();
}

class _QuestionFormState extends State<QuestionForm> {
  final _texts = <String, TextEditingController>{};
  final _choices = <String, QuestionOption>{};
  final _unknown = <String>{};

  @override
  void dispose() {
    for (final text in _texts.values) {
      text.dispose();
    }
    super.dispose();
  }

  TextEditingController _text(String id) =>
      _texts.putIfAbsent(id, TextEditingController.new);

  bool _answered(Question question) =>
      _unknown.contains(question.id) ||
      _choices.containsKey(question.id) ||
      _text(question.id).text.trim().isNotEmpty;

  /// What "I don't know" puts in [field], or null if the contract has no
  /// `unknown` there.
  static String? _unknownFact(String field) => switch (field) {
    'threatened' || 'situation' || 'bill_amount' || 'incident_at' => null,
    _ => 'unknown',
  };

  /// [typed] as the value of [field], or null if it cannot be one.
  static String? _typedFact(String field, String typed) {
    switch (field) {
      case 'threatened' || 'situation':
        return null;
      case 'incident_at':
        // The contract wants the offset, so the time goes in UTC. A date with
        // no time of day is left as words.
        final time = DateTime.tryParse(typed);
        return time == null || !typed.contains(':')
            ? null
            : time.toUtc().toIso8601String();
      case 'bill_amount':
        final digits = typed.replaceAll(
          RegExp(r'₹|rs\.?|inr|/-|,|\s', caseSensitive: false),
          '',
        );
        final amount = num.tryParse(digits);
        return amount != null && amount.isFinite && amount >= 0 ? digits : null;
      default:
        return typed;
    }
  }

  void _submit() {
    final dontKnow = AppLocalizations.of(context).iDontKnow;
    final facts = <String, String>{};
    final said = <String>[];
    for (final question in widget.questions.where(_answered)) {
      final unknown = _unknown.contains(question.id);
      final choice = _choices[question.id];
      final typed = _text(question.id).text.trim();
      final field = question.field;
      if (field != null) {
        final value = unknown
            ? _unknownFact(field)
            : choice?.value ?? _typedFact(field, typed);
        if (value != null) {
          facts[field] = value;
          continue;
        }
      }
      final answer = unknown
          ? dontKnow
          : choice?.label.of(widget.language) ?? typed;
      said.add(
        field == null ? answer : '${question.text.of(widget.language)} $answer',
      );
    }
    widget.onSubmit(facts, said.isEmpty ? null : said.join('\n'));
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final firstTyped = widget.questions
        .where((question) => question.options.isEmpty)
        .firstOrNull;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        for (final question in widget.questions)
          Card(
            child: Padding(
              padding: const EdgeInsets.all(12),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Text(
                    question.text.of(widget.language),
                    style: theme.textTheme.titleMedium,
                  ),
                  const SizedBox(height: 8),
                  if (question.options.isEmpty)
                    TextField(
                      key: Key('answer-${question.id}'),
                      controller: _text(question.id),
                      autofocus: question == firstTyped,
                      keyboardType: question.field == 'bill_amount'
                          ? TextInputType.number
                          : null,
                      decoration: const InputDecoration(
                        border: OutlineInputBorder(),
                      ),
                      onChanged: (_) =>
                          setState(() => _unknown.remove(question.id)),
                    ),
                  const SizedBox(height: 8),
                  Wrap(
                    spacing: 8,
                    runSpacing: 8,
                    children: [
                      for (final option in question.options)
                        if (option.value != 'unknown')
                          _Choice(
                            key: Key('option-${question.id}-${option.value}'),
                            label: option.label.of(widget.language),
                            selected:
                                _choices[question.id]?.value == option.value,
                            onPressed: () => setState(() {
                              _choices[question.id] = option;
                              _unknown.remove(question.id);
                            }),
                          ),
                      _Choice(
                        key: Key('unknown-${question.id}'),
                        label: l10n.iDontKnow,
                        selected: _unknown.contains(question.id),
                        onPressed: () => setState(() {
                          _unknown.add(question.id);
                          _choices.remove(question.id);
                          _text(question.id).clear();
                        }),
                      ),
                    ],
                  ),
                ],
              ),
            ),
          ),
        FilledButton(
          key: const Key('submit-answers'),
          style: FilledButton.styleFrom(minimumSize: const Size.fromHeight(56)),
          onPressed: !widget.busy && widget.questions.any(_answered)
              ? _submit
              : null,
          child: Text(l10n.continueButton),
        ),
      ],
    );
  }
}

class _Choice extends StatelessWidget {
  const _Choice({
    super.key,
    required this.label,
    required this.selected,
    required this.onPressed,
  });

  final String label;
  final bool selected;
  final VoidCallback onPressed;

  @override
  Widget build(BuildContext context) {
    const size = Size(48, 56);
    // In a browser the tap ends the typing but the text field keeps the focus,
    // so a later tap on it would not start the typing again.
    void press() {
      FocusManager.instance.primaryFocus?.unfocus();
      onPressed();
    }

    return Semantics(
      selected: selected,
      child: selected
          ? FilledButton.icon(
              style: FilledButton.styleFrom(minimumSize: size),
              icon: const Icon(Icons.check),
              label: Text(label),
              onPressed: press,
            )
          : OutlinedButton(
              style: OutlinedButton.styleFrom(minimumSize: size),
              onPressed: press,
              child: Text(label),
            ),
    );
  }
}

import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../data/case_controller.dart';
import '../../data/models.dart';
import '../../l10n/app_localizations.dart';

/// The fields that take one of a few values. The rest are typed.
const _choices = {
  'state_code': ['MH', 'other'],
  'hospital_type': ['private', 'government', 'charitable', 'unknown'],
  'fit_to_leave': ['yes', 'no', 'unknown'],
  'under_treatment': ['yes', 'no', 'unknown'],
  'threatened': ['yes', 'no'],
  'insurance': ['none', 'private', 'employer', 'government_scheme', 'unknown'],
  'situation': [
    'discharge_held',
    'emergency_refused',
    'records_refused',
    'overcharging',
    'other',
  ],
};

String _shown(AppLocalizations l10n, String field, Object? value) {
  if (value == null) return l10n.notSet;
  if (!(_choices[field]?.contains(value) ?? false)) return '$value';
  return l10n.factValue(
    field == 'state_code' && value == 'other' ? 'other_state' : '$value',
  );
}

/// What is known about the case, to correct or fill in.
class FactsSection extends StatefulWidget {
  const FactsSection(this.cases, {super.key});

  final CaseController cases;

  @override
  State<FactsSection> createState() => _FactsSectionState();
}

class _FactsSectionState extends State<FactsSection> {
  /// The case whose facts were changed since its plan was last asked for.
  String? _changed;

  CaseController get _cases => widget.cases;

  Future<void> _edit(String field) async {
    final old = _cases.file.facts[field];
    final choices = _choices[field];
    // A one-value record, to tell "closed" from "emptied".
    final answer = await showDialog<(Object?,)>(
      context: context,
      builder: (_) => choices == null
          ? _TextDialog(field, old)
          : _ChoiceDialog(field, choices),
    );
    if (answer == null || !mounted) return;
    final (value,) = answer;
    if (value == old) return;
    _cases.change(
      (file) =>
          file.copyWith(facts: Facts({...file.facts.toJson(), field: value})),
    );
    setState(() => _changed = _cases.file.caseId);
  }

  void _updatePlan() {
    // Agreeing to send the text happens at intake.
    if (!_cases.consent) {
      context.push('/intake');
      return;
    }
    _cases.answer(const {});
    setState(() => _changed = null);
    context.push('/situation');
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final facts = _cases.file.facts;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        const SizedBox(height: 12),
        if (_changed == _cases.file.caseId)
          Padding(
            padding: const EdgeInsets.only(bottom: 12),
            child: FilledButton.icon(
              icon: const Icon(Icons.refresh),
              label: Text(l10n.updatePlan),
              onPressed: _cases.busy ? null : _updatePlan,
            ),
          ),
        Card(
          child: ExpansionTile(
            title: Text(l10n.caseDetails),
            shape: const Border(),
            children: [
              for (final field in Facts.fields)
                ListTile(
                  title: Text(l10n.factLabel(field)),
                  subtitle: Text(_shown(l10n, field, facts[field])),
                  trailing: const Icon(Icons.edit_outlined),
                  onTap: () => _edit(field),
                ),
            ],
          ),
        ),
      ],
    );
  }
}

class _ChoiceDialog extends StatelessWidget {
  const _ChoiceDialog(this.field, this.choices);

  final String field;
  final List<String> choices;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    return SimpleDialog(
      title: Text(l10n.factLabel(field)),
      children: [
        for (final value in [...choices, null])
          SimpleDialogOption(
            padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 16),
            onPressed: () => Navigator.pop(context, (value,)),
            child: Text(_shown(l10n, field, value)),
          ),
      ],
    );
  }
}

class _TextDialog extends StatefulWidget {
  const _TextDialog(this.field, this.value);

  final String field;
  final Object? value;

  @override
  State<_TextDialog> createState() => _TextDialogState();
}

class _TextDialogState extends State<_TextDialog> {
  late final _text = TextEditingController(text: '${widget.value ?? ''}');
  String? _error;

  bool get _isAmount => widget.field == 'bill_amount';

  @override
  void dispose() {
    _text.dispose();
    super.dispose();
  }

  void _save() {
    final typed = _text.text.trim();
    Object? value = typed.isEmpty ? null : typed;
    if (_isAmount && value != null) {
      final amount = num.tryParse(typed.replaceAll(',', ''));
      if (amount == null || !amount.isFinite || amount < 0) {
        setState(() => _error = AppLocalizations.of(context).amountNotNumber);
        return;
      }
      value = amount;
    }
    Navigator.pop(context, (value,));
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final material = MaterialLocalizations.of(context);
    return AlertDialog(
      scrollable: true,
      title: Text(l10n.factLabel(widget.field)),
      content: TextField(
        key: const Key('fact-field'),
        controller: _text,
        autofocus: true,
        keyboardType: _isAmount ? TextInputType.number : null,
        decoration: InputDecoration(errorText: _error),
        onSubmitted: (_) => _save(),
      ),
      actions: [
        TextButton(
          onPressed: () => Navigator.pop(context),
          child: Text(material.cancelButtonLabel),
        ),
        FilledButton(onPressed: _save, child: Text(material.saveButtonLabel)),
      ],
    );
  }
}

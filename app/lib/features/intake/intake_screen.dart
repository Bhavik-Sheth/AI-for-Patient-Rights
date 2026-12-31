import 'package:flutter/services.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../app_scaffold.dart';
import '../../data/case_controller.dart';
import '../../l10n/app_localizations.dart';
import '../situation/plan_view.dart';
import 'mic_slot.dart';
import 'question_form.dart';
import 'turn_widgets.dart';

/// S1: say what happened, then answer the few questions that change the answer.
class IntakeScreen extends StatefulWidget {
  const IntakeScreen({super.key});

  @override
  State<IntakeScreen> createState() => _IntakeScreenState();
}

class _IntakeScreenState extends State<IntakeScreen> {
  /// Kept until the screen is left, so a failed turn can be sent again.
  final _text = TextEditingController();
  bool _refused = false;

  @override
  void dispose() {
    _text.dispose();
    super.dispose();
  }

  Future<void> _sendText() async {
    final text = capped(_text.text);
    if (text.isEmpty) return;
    await _turn(_title(text), (cases) => cases.send(text));
  }

  /// A quick button. Anything typed goes with it.
  Future<void> _choose(String situation, String label) {
    final text = capped(_text.text);
    return _turn(
      text.isEmpty ? label : _title(text),
      (cases) => cases.answer({
        'situation': situation,
      }, message: text.isEmpty ? null : text),
    );
  }

  static String _title(String text) =>
      String.fromCharCodes(text.split('\n').first.runes.take(60));

  /// Runs a turn once the user has agreed, and moves on if there is nothing
  /// left to ask. [title] names a case that has no name yet.
  Future<void> _turn(
    String? title,
    Future<bool> Function(CaseController) run,
  ) async {
    final cases = CaseScope.of(context);
    if (cases.busy) return;
    final agreed = await ensureConsent(context);
    if (!mounted) return;
    setState(() => _refused = !agreed);
    if (!agreed) return;
    // Lets the first typed question take the focus.
    FocusManager.instance.primaryFocus?.unfocus();
    if (title != null) cases.nameCase(title);
    if (!await run(cases) || !mounted) return;
    if (cases.failure == null &&
        cases.questions.isEmpty &&
        ModalRoute.of(context)!.isCurrent) {
      context.pushReplacement('/situation');
    }
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final cases = CaseScope.of(context);
    final file = cases.file;
    final failure = cases.failure;
    final busy = cases.busy;

    return AppScaffold(
      title: l10n.intakeTitle,
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            const StoreNotice(),
            if (busy) TurnProgress(cases.stage),
            if (_refused) Notice(l10n.nothingSent),
            if (failure != null) ...[
              FailureNotice(failure),
              PlanView(file.plan, language: cases.language),
            ],
            if (cases.questions.isNotEmpty)
              QuestionForm(
                key: const Key('question-form'),
                questions: cases.questions,
                language: cases.language,
                busy: busy,
                onSubmit: (facts, message) => _turn(
                  null,
                  (cases) => cases.answer(
                    facts,
                    message: message == null ? null : capped(message),
                  ),
                ),
              )
            else ...[
              Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Expanded(
                    child: TextField(
                      key: const Key('intake-message'),
                      controller: _text,
                      minLines: 3,
                      maxLines: 8,
                      inputFormatters: [LengthLimitingTextInputFormatter(4000)],
                      decoration: InputDecoration(
                        hintText: l10n.intakeHint,
                        hintMaxLines: 3,
                        border: const OutlineInputBorder(),
                      ),
                    ),
                  ),
                  MicSlot(controller: _text),
                ],
              ),
              const SizedBox(height: 12),
              FilledButton.icon(
                key: const Key('send'),
                style: FilledButton.styleFrom(
                  minimumSize: const Size.fromHeight(56),
                ),
                icon: const Icon(Icons.send),
                label: Text(l10n.send),
                onPressed: busy ? null : _sendText,
              ),
              const SizedBox(height: 24),
              Text(l10n.orChoose),
              for (final (situation, label) in [
                ('discharge_held', l10n.quickDischargeHeld),
                ('emergency_refused', l10n.quickEmergencyRefused),
                ('records_refused', l10n.quickRecordsRefused),
                ('overcharging', l10n.quickOvercharged),
              ])
                Padding(
                  padding: const EdgeInsets.only(top: 8),
                  child: OutlinedButton(
                    style: OutlinedButton.styleFrom(
                      minimumSize: const Size.fromHeight(56),
                    ),
                    onPressed: busy ? null : () => _choose(situation, label),
                    child: Text(label, textAlign: TextAlign.center),
                  ),
                ),
            ],
            if (cases.questions.isEmpty &&
                (file.claims.isNotEmpty ||
                    file.plan.isNotEmpty ||
                    file.messages.isNotEmpty))
              TextButton(
                onPressed: () => context.push('/situation'),
                child: Text(l10n.seeSituation),
              ),
          ],
        ),
      ),
    );
  }
}

import 'package:flutter/services.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../app_scaffold.dart';
import '../../data/case_controller.dart';
import '../../data/models.dart';
import '../../data/timers.dart';
import '../../l10n/app_localizations.dart';
import '../case/timer_start.dart';
import '../emergency/helplines.dart';
import '../intake/question_form.dart';
import '../intake/turn_widgets.dart';
import 'claim_card.dart';
import 'plan_view.dart';

/// S2: the right with its source, what to do, and what can be done from here.
class SituationScreen extends StatefulWidget {
  const SituationScreen({super.key});

  @override
  State<SituationScreen> createState() => _SituationScreenState();
}

class _SituationScreenState extends State<SituationScreen> with UnsentText {
  final _scroll = ScrollController();
  bool _refused = false;

  @override
  void dispose() {
    _scroll.dispose();
    super.dispose();
  }

  /// Runs a turn once the user has agreed. True if it went through.
  Future<bool> _turn(Future<bool> Function(CaseController) run) async {
    final cases = CaseScope.of(context);
    if (cases.busy) return false;
    final agreed = await ensureConsent(context);
    if (!mounted) return false;
    setState(() => _refused = !agreed);
    if (!agreed) return false;
    FocusManager.instance.primaryFocus?.unfocus();
    if (!await run(cases) || !mounted) return false;
    // Questions and failures are shown at the top.
    if (cases.failure != null || cases.questions.isNotEmpty) _scroll.jumpTo(0);
    return cases.failure == null;
  }

  Future<void> _ask() async {
    final typed = text.text;
    final message = capped(typed);
    if (message.isEmpty) return;
    final went = await _turn((cases) => cases.send(message));
    // Kept after a failure, to be sent again.
    if (went && mounted && text.text == typed) text.clear();
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final cases = CaseScope.of(context);
    final file = cases.file;
    final empty =
        !cases.busy &&
        cases.failure == null &&
        cases.questions.isEmpty &&
        cases.unconfirmed.isEmpty &&
        file.claims.isEmpty &&
        file.plan.isEmpty &&
        file.messages.isEmpty &&
        file.actions.isEmpty &&
        file.drafts.isEmpty &&
        file.deskCards.isEmpty &&
        file.ladder.isEmpty;

    return AppScaffold(
      title: l10n.situationTitle,
      body: SingleChildScrollView(
        controller: _scroll,
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            const StoreNotice(),
            if (empty) ...[
              Text(l10n.nothingYet, textAlign: TextAlign.center),
              const SizedBox(height: 16),
              FilledButton(
                onPressed: () => context.push('/intake'),
                child: Text(l10n.tellUs),
              ),
            ] else
              ..._answer(context, cases),
          ],
        ),
      ),
    );
  }

  List<Widget> _answer(BuildContext context, CaseController cases) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final file = cases.file;
    final language = cases.language;
    final state = file.facts.stateCode;
    final reply = file.messages.lastOrNull;

    return [
      if (cases.busy) TurnProgress(cases.stage),
      if (_refused) Notice(l10n.nothingSent),
      if (cases.failure case final failure?) FailureNotice(failure),
      if (cases.doneReason == 'step_limit') Notice(l10n.partialAnswer),
      if (cases.questions.isNotEmpty)
        QuestionForm(
          // Keeps what was picked while widgets around it come and go.
          key: const Key('question-form'),
          questions: cases.questions,
          language: language,
          busy: cases.busy,
          onSubmit: (facts, message) => _turn(
            (cases) => cases.answer(
              facts,
              message: message == null ? null : capped(message),
            ),
          ),
        ),
      Padding(
        padding: const EdgeInsets.symmetric(vertical: 8),
        child: Text(l10n.writtenByAi, style: theme.textTheme.bodySmall),
      ),
      // The rules differ from state to state.
      if (state != null) ...[
        Text(switch (state) {
          'MH' || 'other' => l10n.stateLabel,
          'unknown' => l10n.stateNotKnown,
          _ => l10n.stateCodeIs(state),
        }),
        Wrap(
          spacing: 8,
          children: [
            for (final (value, label) in [
              ('MH', l10n.stateMaharashtra),
              ('other', l10n.stateOther),
            ])
              ChoiceChip(
                label: Text(label),
                selected: state == value,
                // A null here would draw the picked chip as switched off.
                onSelected: cases.busy
                    ? null
                    : (_) {
                        // After a failure the same chip tries again.
                        if (state == value && cases.failure == null) return;
                        _turn((cases) => cases.answer({'state_code': value}));
                      },
              ),
          ],
        ),
        const SizedBox(height: 12),
      ],
      for (final claim in file.claims) ClaimCard(claim, language: language),
      for (final unconfirmed in cases.unconfirmed)
        Card(
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Text(l10n.couldNotConfirm, style: theme.textTheme.titleMedium),
                Text(unconfirmed.topic.of(language)),
                for (final helpline in helplines)
                  if (unconfirmed.helplineIds.contains(helpline.id))
                    HelplineTile(helpline),
              ],
            ),
          ),
        ),
      for (final card in file.deskCards)
        _Wide(
          icon: Icons.badge,
          label: l10n.showAtDesk,
          filled: true,
          onPressed: () => context.push('/desk-card/${card.id}'),
        ),
      PlanView(file.plan, language: language),
      for (final action in file.actions) ?_offer(context, cases, action),
      for (final draft in file.drafts)
        _Wide(
          icon: Icons.description,
          label: l10n.readDraft,
          onPressed: () => context.push('/draft/${draft.id}'),
        ),
      if (file.ladder.isNotEmpty)
        _Wide(
          icon: Icons.stairs,
          label: l10n.ladderTitle,
          onPressed: () => context.push('/ladder'),
        ),
      const SizedBox(height: 16),
      if (reply != null && reply.role == 'assistant')
        Card(
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: Text(reply.text),
          ),
        ),
      TextField(
        key: const Key('follow-up'),
        controller: text,
        minLines: 1,
        maxLines: 6,
        inputFormatters: [LengthLimitingTextInputFormatter(4000)],
        decoration: InputDecoration(
          labelText: l10n.followUpLabel,
          border: const OutlineInputBorder(),
        ),
      ),
      const SizedBox(height: 8),
      FilledButton.icon(
        key: const Key('send-follow-up'),
        icon: const Icon(Icons.send),
        label: Text(l10n.send),
        onPressed: cases.busy ? null : _ask,
      ),
      if (file.agentSteps.isNotEmpty)
        ExpansionTile(
          tilePadding: EdgeInsets.zero,
          title: Text(l10n.howWorkedOut),
          children: [
            for (final step in file.agentSteps)
              ListTile(
                contentPadding: EdgeInsets.zero,
                leading: Icon(step.ok ? Icons.check : Icons.close),
                title: Text(step.summary),
              ),
          ],
        ),
    ];
  }

  /// The button for something the agent offered, if this screen can do it.
  /// `share_draft` is left to the draft screen.
  Widget? _offer(
    BuildContext context,
    CaseController cases,
    AgentAction action,
  ) {
    final label = action.label.of(cases.language);
    switch (action.type) {
      case 'start_timer':
        if (timerHours(action) == null) return null;
        // Once it runs, the way to its countdown takes the button's place.
        if (hasTimer(cases.file, action.id)) {
          return _Wide(
            icon: Icons.timer,
            label: AppLocalizations.of(context).timersTitle,
            onPressed: () => context.push('/case'),
          );
        }
        // Asks when to start from, and records the approval itself.
        return _Wide(
          icon: Icons.timer,
          label: label,
          onPressed: () => askAndStartTimer(context, action),
        );
      case 'call':
        final phone = action.payload['phone'];
        if (phone is! String) return null;
        return _Wide(
          icon: Icons.call,
          label: label,
          onPressed: () {
            cases.approve(action);
            openUri(context, telUri(phone));
          },
        );
      case 'open_link':
        final url = Uri.tryParse('${action.payload['url']}');
        if (url == null || !url.scheme.startsWith('http')) return null;
        return _Wide(
          icon: Icons.open_in_new,
          label: label,
          onPressed: () {
            cases.approve(action);
            openUri(context, url);
          },
        );
      default:
        return null;
    }
  }
}

class _Wide extends StatelessWidget {
  const _Wide({
    required this.icon,
    required this.label,
    required this.onPressed,
    this.filled = false,
  });

  final IconData icon;
  final String label;
  final VoidCallback onPressed;
  final bool filled;

  @override
  Widget build(BuildContext context) {
    final size = Size.fromHeight(filled ? 64 : 48);
    return Padding(
      padding: const EdgeInsets.only(bottom: 8),
      child: filled
          ? FilledButton.icon(
              style: FilledButton.styleFrom(minimumSize: size),
              icon: Icon(icon),
              label: Text(label),
              onPressed: onPressed,
            )
          : OutlinedButton.icon(
              style: OutlinedButton.styleFrom(minimumSize: size),
              icon: Icon(icon),
              label: Text(label),
              onPressed: onPressed,
            ),
    );
  }
}

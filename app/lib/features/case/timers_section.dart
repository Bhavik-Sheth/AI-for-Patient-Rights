import 'dart:math';

import 'package:clock/clock.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../data/case_controller.dart';
import '../../data/models.dart';
import '../../data/timers.dart';
import '../../l10n/app_localizations.dart';
import 'case_screen.dart';
import 'day_and_time.dart';
import 'timer_start.dart';

/// The timers that can be started, those running and those that ran out.
class TimersSection extends StatelessWidget {
  const TimersSection(this.cases, {super.key});

  final CaseController cases;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final file = cases.file;
    // One button for each ID, and none once it has a timer.
    final offers = {
      for (final action in file.actions)
        if (timerHours(action) != null && !hasTimer(file, action.id))
          action.id: action,
    }.values;
    final timers = [
      for (final timer in file.timers)
        if (timer.state != 'stopped') timer,
    ];
    if (offers.isEmpty && timers.isEmpty) return const SizedBox.shrink();

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        SectionTitle(l10n.timersTitle),
        for (final timer in timers)
          _TimerCard(timer, cases, key: ValueKey(timer.id)),
        for (final action in offers)
          _OfferCard(action, cases, key: ValueKey(action.id)),
      ],
    );
  }
}

class _OfferCard extends StatelessWidget {
  const _OfferCard(this.action, this.cases, {super.key});

  final AgentAction action;
  final CaseController cases;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final claim = cases.file.claims
        .where((claim) => claim.id == action.payload['claim_id'])
        .firstOrNull;
    // Null if the address from the server cannot be read.
    final url = claim == null ? null : Uri.tryParse(claim.source.url);
    return _Padded(
      children: [
        Text(
          action.label.of(cases.language),
          style: theme.textTheme.titleMedium,
        ),
        // A limit is called legal only when the claim for it is here.
        if (action.payload['basis'] != 'legal')
          Text(l10n.promisedTime)
        else if (claim != null)
          Text(l10n.legalLimit),
        // The limit is shown only with the words it rests on.
        if (claim != null) ...[
          const SizedBox(height: 8),
          Text(claim.text.of(cases.language)),
          Text('“${claim.quote}”', style: theme.textTheme.bodySmall),
          TextButton(
            style: TextButton.styleFrom(
              alignment: AlignmentDirectional.centerStart,
              padding: EdgeInsets.zero,
              textStyle: theme.textTheme.bodySmall,
            ),
            onPressed: () async {
              final messenger = ScaffoldMessenger.of(context);
              if (url == null || !await launchUrl(url)) {
                messenger.showSnackBar(
                  SnackBar(content: Text(l10n.couldNotOpenLink)),
                );
              }
            },
            child: Text(
              l10n.sourceChecked(
                url?.host ?? claim.source.url,
                checkedDate(context, claim.source.checkedOn),
              ),
            ),
          ),
        ],
        const SizedBox(height: 8),
        FilledButton.icon(
          icon: const Icon(Icons.timer_outlined),
          label: Text(l10n.startTimer),
          onPressed: () => askAndStartTimer(context, action),
        ),
      ],
    );
  }
}

class _TimerCard extends StatelessWidget {
  const _TimerCard(this.timer, this.cases, {super.key});

  final CaseTimer timer;
  final CaseController cases;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final big = theme.textTheme.headlineMedium?.copyWith(
      fontWeight: FontWeight.w700,
    );
    final then = timer.text.of(cases.language);

    if (timer.state == 'running') {
      return _Padded(
        children: [
          Text(l10n.timeLeft(_left(timer.dueAt)), style: big),
          Text(l10n.dueAt(dayAndTime(context, timer.dueAt))),
          Text(l10n.whenItRunsOut(then)),
          const SizedBox(height: 8),
          OutlinedButton.icon(
            icon: const Icon(Icons.timer_off_outlined),
            label: Text(l10n.stopTimer),
            onPressed: () => stopTimer(cases, timer.id),
          ),
        ],
      );
    }

    final rung = _nextRung();
    return _Padded(
      children: [
        Text(
          l10n.timePassed,
          style: big?.copyWith(color: theme.colorScheme.error),
        ),
        Text(l10n.ranOutAt(dayAndTime(context, timer.dueAt))),
        Text(then),
        if (rung != null) ...[
          const SizedBox(height: 8),
          Text(
            l10n.nextStep(
              rung.who.of(cases.language),
              rung.how.of(cases.language),
            ),
            style: theme.textTheme.titleMedium,
          ),
          const SizedBox(height: 8),
          FilledButton(
            onPressed: () => context.push('/ladder'),
            child: Text(l10n.ladderTitle),
          ),
        ],
      ],
    );
  }

  /// Each timer that has run out moves one step up the ladder.
  Rung? _nextRung() {
    final ladder = [...cases.file.ladder]
      ..sort((a, b) => a.order.compareTo(b.order));
    if (ladder.isEmpty) return null;
    final passed = cases.file.timers.where((t) => t.state == 'fired').length;
    return ladder[min(passed, ladder.length - 1)];
  }

  /// `h:mm:ss`, rounded up.
  static String _left(DateTime due) {
    final seconds = max(
      0,
      (due.difference(clock.now()).inMilliseconds / 1000).ceil(),
    );
    String two(int n) => '$n'.padLeft(2, '0');
    return '${seconds ~/ 3600}:${two(seconds ~/ 60 % 60)}:${two(seconds % 60)}';
  }
}

class _Padded extends StatelessWidget {
  const _Padded({required this.children});

  final List<Widget> children;

  @override
  Widget build(BuildContext context) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: children,
        ),
      ),
    );
  }
}

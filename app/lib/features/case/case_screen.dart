import 'dart:async';

import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../app_scaffold.dart';
import '../../data/case_controller.dart';
import '../../data/case_store.dart';
import '../../data/timers.dart';
import '../../l10n/app_localizations.dart';
import 'facts_section.dart';
import 'timeline_section.dart';
import 'timers_section.dart';

class CaseScreen extends StatefulWidget {
  const CaseScreen({super.key});

  @override
  State<CaseScreen> createState() => _CaseScreenState();
}

class _CaseScreenState extends State<CaseScreen> {
  late final Timer _tick;

  @override
  void initState() {
    super.initState();
    _tick = Timer.periodic(const Duration(seconds: 1), (_) => _countDown());
    // A timer may have run out while the app was closed.
    WidgetsBinding.instance.addPostFrameCallback((_) => _countDown());
  }

  @override
  void dispose() {
    _tick.cancel();
    super.dispose();
  }

  void _countDown() {
    if (!mounted) return;
    final cases = CaseScope.of(context);
    if (!cases.file.timers.any((timer) => timer.state == 'running')) return;
    runOutTimers(cases);
    setState(() {});
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final colors = Theme.of(context).colorScheme;
    final cases = CaseScope.of(context);
    final problem = cases.storeProblem;
    return AppScaffold(
      title: l10n.tabCase,
      tab: 1,
      // Not a lazy list: the sections keep their state when scrolled away.
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            if (problem != null)
              Card(
                color: colors.errorContainer,
                child: Padding(
                  padding: const EdgeInsets.all(16),
                  child: Text(
                    problem == StoreProblem.unavailable
                        ? l10n.storeUnavailable
                        : l10n.storeUnreadable,
                    style: TextStyle(color: colors.onErrorContainer),
                  ),
                ),
              ),
            TimersSection(cases),
            FactsSection(cases),
            TimelineSection(cases),
            _Documents(cases),
          ],
        ),
      ),
    );
  }
}

/// A heading between the parts of the case.
class SectionTitle extends StatelessWidget {
  const SectionTitle(this.text, {super.key});

  final String text;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(top: 12, bottom: 8),
      child: Text(text, style: Theme.of(context).textTheme.titleLarge),
    );
  }
}

class _Documents extends StatelessWidget {
  const _Documents(this.cases);

  final CaseController cases;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final file = cases.file;

    Widget link(IconData icon, String title, String location) => Card(
      child: ListTile(
        leading: Icon(icon),
        title: Text(title),
        trailing: const Icon(Icons.chevron_right),
        onTap: () => context.push(location),
      ),
    );

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        SectionTitle(l10n.documentsTitle),
        if (file.deskCards.isEmpty &&
            file.drafts.isEmpty &&
            file.ladder.isEmpty)
          Text(l10n.documentsEmpty),
        for (final card in file.deskCards)
          link(
            Icons.badge_outlined,
            l10n.savedDeskCard(card.title.of(cases.language)),
            '/desk-card/${card.id}',
          ),
        for (final draft in file.drafts)
          link(
            Icons.description_outlined,
            l10n.savedDraft(draft.subject),
            '/draft/${draft.id}',
          ),
        if (file.ladder.isNotEmpty)
          link(Icons.stairs, l10n.ladderTitle, '/ladder'),
      ],
    );
  }
}

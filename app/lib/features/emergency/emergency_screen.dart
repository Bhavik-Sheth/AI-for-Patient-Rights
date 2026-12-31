import 'package:flutter/services.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../app_scaffold.dart';
import '../../data/case_controller.dart';
import '../../l10n/app_localizations.dart';
import '../case/day_and_time.dart';
import 'helplines.dart';

class EmergencyScreen extends StatelessWidget {
  const EmergencyScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final cases = CaseScope.of(context);
    final cards = [for (final helpline in helplines) _HelplineCard(helpline)];
    return AppScaffold(
      title: l10n.emergency,
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          // 112 and 108 stay first.
          ...cards.take(2),
          for (final card in cases.file.deskCards)
            Padding(
              padding: const EdgeInsets.only(bottom: 12),
              child: FilledButton.tonalIcon(
                icon: const Icon(Icons.badge_outlined),
                label: Text(l10n.savedDeskCard(card.title.of(cases.language))),
                onPressed: () => context.push('/desk-card/${card.id}'),
              ),
            ),
          ...cards.skip(2),
        ],
      ),
    );
  }
}

Future<void> _open(BuildContext context, Uri uri, String failed) async {
  final messenger = ScaffoldMessenger.of(context);
  if (!await launchUrl(uri)) {
    messenger.showSnackBar(SnackBar(content: Text(failed)));
  }
}

class _HelplineCard extends StatelessWidget {
  const _HelplineCard(this.helpline);

  final Helpline helpline;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final number = helpline.number;
    final source = Uri.parse(helpline.sourceUrl);

    Future<void> call() => _open(
      context,
      Uri(scheme: 'tel', path: number!.replaceAll(' ', '')),
      l10n.couldNotOpen,
    );

    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text(
              l10n.helplineName(helpline.id),
              style: theme.textTheme.titleMedium,
            ),
            if (number != null)
              InkWell(
                onTap: call,
                child: Padding(
                  padding: const EdgeInsets.symmetric(vertical: 4),
                  child: Text(
                    number,
                    style: theme.textTheme.headlineMedium?.copyWith(
                      color: theme.colorScheme.error,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                ),
              ),
            Text(l10n.helplineNote(helpline.id)),
            const SizedBox(height: 12),
            if (number != null) ...[
              FilledButton.icon(
                icon: const Icon(Icons.call),
                label: Text(l10n.callNumber(number)),
                onPressed: call,
              ),
              TextButton.icon(
                icon: const Icon(Icons.copy),
                label: Text(l10n.copyNumber),
                onPressed: () async {
                  final messenger = ScaffoldMessenger.of(context);
                  await Clipboard.setData(ClipboardData(text: number));
                  messenger.showSnackBar(
                    SnackBar(content: Text(l10n.copiedNumber(number))),
                  );
                },
              ),
            ] else
              OutlinedButton.icon(
                key: Key('open-${helpline.id}'),
                icon: const Icon(Icons.open_in_new),
                label: Text(l10n.openWebsite),
                onPressed: () => _open(context, source, l10n.couldNotOpenLink),
              ),
            TextButton(
              style: TextButton.styleFrom(
                alignment: AlignmentDirectional.centerStart,
                padding: EdgeInsets.zero,
                textStyle: theme.textTheme.bodySmall,
              ),
              onPressed: () => _open(context, source, l10n.couldNotOpenLink),
              child: Text(
                l10n.sourceChecked(
                  source.host,
                  checkedDate(context, helpline.checkedOn),
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

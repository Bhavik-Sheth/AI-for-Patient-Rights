import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';
import 'package:url_launcher/url_launcher.dart';
import 'package:uuid/uuid.dart';

import '../../app_scaffold.dart';
import '../../data/case_controller.dart';
import '../../data/models.dart';
import '../../l10n/app_localizations.dart';
import '../../placeholder_body.dart';
import '../case/day_and_time.dart';

/// Where to complain, lowest step first.
class LadderScreen extends StatelessWidget {
  const LadderScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final rungs = [...CaseScope.of(context).file.ladder]
      ..sort((a, b) => a.order.compareTo(b.order));
    return AppScaffold(
      title: l10n.ladderTitle,
      body: rungs.isEmpty
          ? PlaceholderBody(l10n.ladderEmpty)
          : ListView(
              padding: const EdgeInsets.all(16),
              children: [
                for (final rung in rungs) _RungCard(rung),
                Text(
                  l10n.aiNotice,
                  style: Theme.of(context).textTheme.bodySmall,
                ),
              ],
            ),
    );
  }
}

class _RungCard extends StatelessWidget {
  const _RungCard(this.rung);

  final Rung rung;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final cases = CaseScope.of(context);
    final language = cases.language;
    final checkedOn = rung.checkedOn;
    // A number or link with no date it was checked on is not verified.
    final number = checkedOn == null ? null : rung.phone;
    final url = checkedOn == null ? null : Uri.tryParse(rung.url ?? '');

    /// The tap goes on the timeline, then the device takes over.
    Future<void> open(String label, Uri uri, String failed) async {
      final messenger = ScaffoldMessenger.of(context);
      cases.addEvent(
        TimelineEvent(
          id: const Uuid().v4(),
          at: DateTime.now(),
          type: 'approval',
          text: label,
        ),
      );
      if (!await launchUrl(uri)) {
        messenger.showSnackBar(SnackBar(content: Text(failed)));
      }
    }

    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text(
              '${rung.order}. ${rung.who.of(language)}',
              style: theme.textTheme.titleMedium,
            ),
            const SizedBox(height: 8),
            Text(l10n.ladderHow, style: theme.textTheme.labelLarge),
            Text(rung.how.of(language)),
            const SizedBox(height: 8),
            Text(l10n.ladderMoveUp, style: theme.textTheme.labelLarge),
            Text(rung.moveUpWhen.of(language)),
            const SizedBox(height: 12),
            if (number == null)
              Text(l10n.noVerifiedNumber)
            else ...[
              FilledButton.icon(
                icon: const Icon(Icons.call),
                label: Text(l10n.callNumber(number)),
                onPressed: () => open(
                  l10n.callNumber(number),
                  Uri(scheme: 'tel', path: number.replaceAll(' ', '')),
                  l10n.couldNotOpen,
                ),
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
              Text(
                l10n.numberChecked(checkedDate(context, checkedOn!)),
                style: theme.textTheme.bodySmall,
              ),
            ],
            if (url != null && (url.isScheme('https') || url.isScheme('http')))
              OutlinedButton.icon(
                icon: const Icon(Icons.open_in_new),
                label: Text(l10n.openHost(url.host)),
                onPressed: () =>
                    open(l10n.openHost(url.host), url, l10n.couldNotOpenLink),
              ),
          ],
        ),
      ),
    );
  }
}

import 'package:material_ui/material_ui.dart';

import '../../data/models.dart';
import '../../l10n/app_localizations.dart';
import '../case/day_and_time.dart';
import '../intake/turn_widgets.dart';

/// A checked statement with the words it comes from and where to check them.
class ClaimCard extends StatelessWidget {
  const ClaimCard(this.claim, {super.key, required this.language});

  final Claim claim;
  final String language;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final source = claim.source;
    final section = source.section;
    final url = Uri.tryParse(source.url);
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text(claim.text.of(language), style: theme.textTheme.titleMedium),
            Container(
              margin: const EdgeInsets.symmetric(vertical: 12),
              padding: const EdgeInsets.only(left: 12),
              decoration: BoxDecoration(
                border: Border(
                  left: BorderSide(color: theme.colorScheme.primary, width: 4),
                ),
              ),
              child: Text(
                '“${claim.quote}”',
                style: const TextStyle(fontStyle: FontStyle.italic),
              ),
            ),
            Text(
              section == null
                  ? source.title
                  : l10n.sourceSection(source.title, section),
            ),
            TextButton(
              style: TextButton.styleFrom(
                alignment: AlignmentDirectional.centerStart,
                padding: EdgeInsets.zero,
              ),
              // Only web pages are opened.
              onPressed: url != null && url.scheme.startsWith('http')
                  ? () => openUri(context, url)
                  : null,
              child: Text(source.url),
            ),
            Text(
              l10n.checkedOn(checkedDate(context, source.checkedOn)),
              style: theme.textTheme.bodySmall,
            ),
          ],
        ),
      ),
    );
  }
}

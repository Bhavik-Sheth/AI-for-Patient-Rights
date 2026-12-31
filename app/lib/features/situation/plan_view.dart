import 'package:material_ui/material_ui.dart';

import '../../data/models.dart';
import '../../l10n/app_localizations.dart';

/// The steps under now, today and this week.
class PlanView extends StatelessWidget {
  const PlanView(this.steps, {super.key, required this.language});

  final List<PlanStep> steps;
  final String language;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        for (final (slot, heading) in [
          ('now', l10n.planNow),
          ('today', l10n.planToday),
          ('this_week', l10n.planThisWeek),
        ])
          if (steps.any((step) => step.when == slot)) ...[
            Padding(
              padding: const EdgeInsets.symmetric(vertical: 8),
              child: Text(heading, style: theme.textTheme.titleMedium),
            ),
            for (final step in steps)
              if (step.when == slot)
                Card(
                  child: ListTile(
                    leading: Icon(
                      step.done ? Icons.check_circle : Icons.circle_outlined,
                    ),
                    title: Text(step.text.of(language)),
                  ),
                ),
          ],
      ],
    );
  }
}

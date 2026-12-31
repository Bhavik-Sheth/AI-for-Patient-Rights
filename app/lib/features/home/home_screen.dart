import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../app_scaffold.dart';
import '../../data/case_controller.dart';
import '../../data/timers.dart';
import '../../l10n/app_localizations.dart';

class HomeScreen extends StatelessWidget {
  const HomeScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final cases = CaseScope.of(context);
    final hindi = cases.language == 'hi';
    return AppScaffold(
      title: l10n.appName,
      tab: 0,
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          Align(
            alignment: AlignmentDirectional.centerEnd,
            child: OutlinedButton.icon(
              key: const Key('language-switch'),
              icon: const Icon(Icons.translate),
              // Each language is named in its own script.
              label: Text(hindi ? l10n.languageEnglish : l10n.languageHindi),
              onPressed: () {
                cases.language = hindi ? 'en' : 'hi';
                rescheduleTimers(cases);
              },
            ),
          ),
          const SizedBox(height: 8),
          FilledButton(
            style: FilledButton.styleFrom(
              backgroundColor: theme.colorScheme.primaryContainer,
              foregroundColor: theme.colorScheme.onPrimaryContainer,
              minimumSize: const Size.fromHeight(120),
              padding: const EdgeInsets.all(24),
              shape: RoundedRectangleBorder(
                borderRadius: BorderRadius.circular(12),
              ),
              textStyle: theme.textTheme.headlineSmall?.copyWith(
                fontWeight: FontWeight.w700,
              ),
            ),
            onPressed: () => context.push('/intake'),
            child: Text(l10n.whatIsHappening, textAlign: TextAlign.center),
          ),
          const SizedBox(height: 24),
          _Door(
            key: const Key('door-rights'),
            icon: Icons.gavel,
            title: l10n.doorRights,
            note: l10n.doorRightsNote,
            onTap: () => context.push('/situation'),
          ),
          _Door(
            key: const Key('door-help'),
            icon: Icons.volunteer_activism,
            title: l10n.tabHelp,
            note: l10n.doorHelpNote,
            onTap: () => context.go('/help'),
          ),
          _Door(
            key: const Key('door-insurance'),
            icon: Icons.shield,
            title: l10n.tabInsurance,
            note: l10n.doorInsuranceNote,
            onTap: () => context.go('/insurance'),
          ),
        ],
      ),
    );
  }
}

class _Door extends StatelessWidget {
  const _Door({
    super.key,
    required this.icon,
    required this.title,
    required this.note,
    required this.onTap,
  });

  final IconData icon;
  final String title;
  final String note;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return Card(
      child: ListTile(
        minTileHeight: 72,
        leading: Icon(icon, color: Theme.of(context).colorScheme.primary),
        title: Text(title),
        subtitle: Text(note),
        trailing: const Icon(Icons.chevron_right),
        onTap: onTap,
      ),
    );
  }
}

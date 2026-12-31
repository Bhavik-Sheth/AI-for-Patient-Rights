import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import 'features/account/account.dart';
import 'l10n/app_localizations.dart';

/// Same default as the agent client: no `--dart-define` means the fake.
const _sampleData =
    String.fromEnvironment('AGENT', defaultValue: 'fake') == 'fake';

const _tabs = ['/', '/case', '/help', '/insurance'];

/// The frame of every screen: title, Emergency button, sample-data banner and,
/// on the four tab screens, the bottom tabs.
class AppScaffold extends StatelessWidget {
  const AppScaffold({
    super.key,
    required this.title,
    required this.body,
    this.tab,
  });

  final String title;
  final Widget body;

  /// Index of the bottom tab this screen is, or null for any other screen.
  final int? tab;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final colors = Theme.of(context).colorScheme;
    final router = GoRouter.of(context);

    return Scaffold(
      appBar: AppBar(
        // A screen opened by its address has nothing to go back to.
        leading: tab == null && !router.canPop()
            ? IconButton(
                icon: const Icon(Icons.home),
                tooltip: l10n.tabHome,
                onPressed: () => router.go('/'),
              )
            : null,
        // A long title shrinks beside the Emergency button; it is never cut.
        title: FittedBox(fit: BoxFit.scaleDown, child: Text(title)),
        actions: [
          // Sign-in is offered from the Case tab only.
          if (tab == 1)
            IconButton(
              key: const Key('account-button'),
              tooltip: l10n.accountTitle,
              icon: Badge(
                isLabelVisible:
                    AccountScope.maybeOf(context)?.conflicts.isNotEmpty ??
                    false,
                child: const Icon(Icons.account_circle_outlined),
              ),
              onPressed: () => router.push('/account'),
            ),
          Padding(
            padding: const EdgeInsets.only(right: 8),
            child: FilledButton.icon(
              key: const Key('emergency-button'),
              style: FilledButton.styleFrom(
                backgroundColor: colors.error,
                foregroundColor: colors.onError,
              ),
              icon: const Icon(Icons.emergency),
              label: Text(l10n.emergency),
              onPressed: () {
                if (GoRouterState.of(context).uri.path != '/emergency') {
                  router.push('/emergency');
                }
              },
            ),
          ),
        ],
      ),
      body: SafeArea(
        child: Column(
          children: [
            if (_sampleData)
              Container(
                width: double.infinity,
                color: colors.secondaryContainer,
                padding: const EdgeInsets.symmetric(vertical: 4),
                child: Text(
                  l10n.sampleData,
                  textAlign: TextAlign.center,
                  style: TextStyle(color: colors.onSecondaryContainer),
                ),
              ),
            Expanded(child: body),
          ],
        ),
      ),
      bottomNavigationBar: tab == null
          ? null
          : NavigationBar(
              selectedIndex: tab!,
              onDestinationSelected: (index) => router.go(_tabs[index]),
              destinations: [
                NavigationDestination(
                  icon: const Icon(Icons.home_outlined),
                  selectedIcon: const Icon(Icons.home),
                  label: l10n.tabHome,
                ),
                NavigationDestination(
                  icon: const Icon(Icons.folder_outlined),
                  selectedIcon: const Icon(Icons.folder),
                  label: l10n.tabCase,
                ),
                NavigationDestination(
                  icon: const Icon(Icons.volunteer_activism_outlined),
                  selectedIcon: const Icon(Icons.volunteer_activism),
                  label: l10n.tabHelp,
                ),
                NavigationDestination(
                  icon: const Icon(Icons.shield_outlined),
                  selectedIcon: const Icon(Icons.shield),
                  label: l10n.tabInsurance,
                ),
              ],
            ),
    );
  }
}

import 'package:material_ui/material_ui.dart';

import '../../app_scaffold.dart';
import '../../data/sync_service.dart';
import '../../l10n/app_localizations.dart';
import 'account.dart';

class AccountScreen extends StatelessWidget {
  const AccountScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final account = AccountScope.maybeOf(context);
    return AppScaffold(
      title: l10n.accountTitle,
      body: ListView(
        padding: const EdgeInsets.all(24),
        children: account == null || !account.isSetUp
            ? [Text(l10n.accountNotSetUp)]
            : account.signedIn
            ? _signedIn(context, account)
            : _signedOut(context, account),
      ),
    );
  }

  List<Widget> _signedOut(BuildContext context, Account account) {
    final l10n = AppLocalizations.of(context);
    return [
      Text(l10n.accountWhy),
      const SizedBox(height: 16),
      FilledButton(
        onPressed: () async {
          final messenger = ScaffoldMessenger.of(context);
          try {
            await account.signIn();
          } catch (_) {
            messenger.showSnackBar(
              SnackBar(content: Text(l10n.accountSignInFailed)),
            );
          }
        },
        child: Text(l10n.accountSignIn),
      ),
    ];
  }

  List<Widget> _signedIn(BuildContext context, Account account) {
    final l10n = AppLocalizations.of(context);
    final conflicts = account.conflicts;
    return [
      Text(l10n.accountSignedIn),
      const SizedBox(height: 8),
      // A conflict says for itself why something is not saved.
      if (account.saving)
        Text(l10n.accountSaving)
      else if (account.failed)
        Text(l10n.accountNotSaved)
      else if (conflicts.isEmpty)
        Text(account.unsaved ? l10n.accountSomeLocal : l10n.accountSaved),
      for (final conflict in conflicts) _conflict(context, account, conflict),
      const SizedBox(height: 16),
      OutlinedButton(
        onPressed: () => _askSignOut(context, account),
        child: Text(l10n.accountSignOut),
      ),
    ];
  }

  Widget _conflict(
    BuildContext context,
    Account account,
    SyncConflict conflict,
  ) {
    final l10n = AppLocalizations.of(context);
    final saved = conflict.saved;
    final local = account.cases.load(saved.caseId);
    final name = saved.title.isNotEmpty
        ? saved.title
        : saved.facts.hospitalName;
    return Card(
      margin: const EdgeInsets.only(top: 16),
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text(
              l10n.accountConflictTitle,
              style: Theme.of(context).textTheme.titleMedium,
            ),
            if (name != null) Text(name),
            const SizedBox(height: 8),
            Text(l10n.accountConflictBody),
            const SizedBox(height: 8),
            if (local != null)
              Text(
                l10n.accountConflictHere(
                  local.timeline.length,
                  local.messages.length,
                ),
              ),
            Text(
              l10n.accountConflictThere(
                saved.timeline.length,
                saved.messages.length,
              ),
            ),
            const SizedBox(height: 8),
            OutlinedButton(
              onPressed: account.saving
                  ? null
                  : () => account.keepLocal(conflict),
              child: Text(l10n.accountKeepDevice),
            ),
            OutlinedButton(
              onPressed: account.saving
                  ? null
                  : () => account.keepSaved(conflict),
              child: Text(l10n.accountKeepAccount),
            ),
          ],
        ),
      ),
    );
  }

  Future<void> _askSignOut(BuildContext context, Account account) async {
    final l10n = AppLocalizations.of(context);
    final messenger = ScaffoldMessenger.of(context);
    final remove = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        scrollable: true,
        title: Text(l10n.accountSignOutTitle),
        content: Text(
          [
            l10n.accountSignOutBody,
            if (account.unsaved) l10n.accountSignOutUnsaved,
          ].join('\n\n'),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context),
            child: Text(l10n.accountCancel),
          ),
          TextButton(
            onPressed: () => Navigator.pop(context, true),
            child: Text(l10n.accountSignOutRemove),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(context, false),
            child: Text(l10n.accountSignOutKeep),
          ),
        ],
      ),
    );
    if (remove == null) return;
    if (!await account.signOut(removeCopy: remove)) {
      messenger.showSnackBar(SnackBar(content: Text(l10n.accountRemoveFailed)));
    }
  }
}

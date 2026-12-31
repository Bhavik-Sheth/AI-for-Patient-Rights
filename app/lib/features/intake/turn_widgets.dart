/// What the two screens that run turns share: consent, progress, failures and
/// helplines.
library;

import 'package:material_ui/material_ui.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../data/agent_api.dart';
import '../../data/case_controller.dart';
import '../../data/case_store.dart';
import '../../l10n/app_localizations.dart';
import '../emergency/helplines.dart';

/// A text box that gets back what the agent has not answered yet when its
/// screen is opened again, and is emptied once that has been answered.
mixin UnsentText<T extends StatefulWidget> on State<T> {
  final text = TextEditingController();
  bool _opened = false;
  String? _unsent;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    final unsent = CaseScope.of(context).unsent;
    if (!_opened) {
      _opened = true;
      text.text = unsent ?? '';
    } else if (unsent == null && text.text.trim() == _unsent) {
      text.clear();
    }
    _unsent = unsent;
  }

  @override
  void dispose() {
    text.dispose();
    super.dispose();
  }
}

/// [text] trimmed and cut to the contract's 4000 characters.
String capped(String text) =>
    String.fromCharCodes(text.trim().runes.take(4000));

/// True if the user has agreed, now or before, that text goes to the model.
Future<bool> ensureConsent(BuildContext context) async {
  final cases = CaseScope.of(context);
  if (cases.consent) return true;
  final l10n = AppLocalizations.of(context);
  final agreed = await showModalBottomSheet<bool>(
    context: context,
    isScrollControlled: true,
    useSafeArea: true,
    builder: (sheet) => SingleChildScrollView(
      padding: const EdgeInsets.all(24),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        mainAxisSize: MainAxisSize.min,
        children: [
          Text(l10n.consentTitle, style: Theme.of(sheet).textTheme.titleLarge),
          const SizedBox(height: 12),
          Text(l10n.consentBody),
          const SizedBox(height: 24),
          FilledButton(
            onPressed: () => Navigator.pop(sheet, true),
            child: Text(l10n.consentAgree),
          ),
          TextButton(
            onPressed: () => Navigator.pop(sheet, false),
            child: Text(l10n.consentRefuse),
          ),
        ],
      ),
    ),
  );
  if (agreed != true) return false;
  cases.giveConsent();
  return true;
}

/// Opens a `tel:` or web address, and says so if the device cannot.
Future<void> openUri(BuildContext context, Uri uri) async {
  final l10n = AppLocalizations.of(context);
  final messenger = ScaffoldMessenger.of(context);
  final failed = uri.scheme == 'tel'
      ? l10n.couldNotOpen
      : l10n.couldNotOpenLink;
  if (!await launchUrl(uri)) {
    messenger.showSnackBar(SnackBar(content: Text(failed)));
  }
}

Uri telUri(String number) =>
    Uri(scheme: 'tel', path: number.replaceAll(RegExp(r'[^0-9+]'), ''));

/// A helpline to tap: it calls the number, or opens the website if there is
/// none.
class HelplineTile extends StatelessWidget {
  const HelplineTile(this.helpline, {super.key});

  final Helpline helpline;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final number = helpline.number;
    final name = l10n.helplineName(helpline.id);
    return ListTile(
      contentPadding: EdgeInsets.zero,
      leading: Icon(number == null ? Icons.open_in_new : Icons.call),
      title: Text(number == null ? name : l10n.helplineNumber(name, number)),
      subtitle: Text(l10n.helplineNote(helpline.id)),
      onTap: () => openUri(
        context,
        number == null ? Uri.parse(helpline.sourceUrl) : telUri(number),
      ),
    );
  }
}

/// A line that has to be noticed.
class Notice extends StatelessWidget {
  const Notice(this.text, {super.key});

  final String text;

  @override
  Widget build(BuildContext context) {
    final colors = Theme.of(context).colorScheme;
    return Card(
      color: colors.secondaryContainer,
      child: Padding(
        padding: const EdgeInsets.all(12),
        child: Text(text, style: TextStyle(color: colors.onSecondaryContainer)),
      ),
    );
  }
}

/// Says when the device could not read or cannot keep what is saved.
class StoreNotice extends StatelessWidget {
  const StoreNotice({super.key});

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    return switch (CaseScope.of(context).storeProblem) {
      null => const SizedBox.shrink(),
      StoreProblem.unreadable => Notice(l10n.storeUnreadable),
      StoreProblem.unavailable => Notice(l10n.storeUnavailable),
    };
  }
}

class TurnProgress extends StatelessWidget {
  const TurnProgress(this.stage, {super.key});

  final String? stage;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    return Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          const LinearProgressIndicator(),
          const SizedBox(height: 8),
          Text(switch (stage) {
            'understanding' => l10n.stageUnderstanding,
            'searching' => l10n.stageSearching,
            'checking' => l10n.stageChecking,
            'writing' => l10n.stageWriting,
            _ => l10n.stageSending,
          }),
        ],
      ),
    );
  }
}

/// How the last turn went wrong, with the helplines to turn to instead.
class FailureNotice extends StatelessWidget {
  const FailureNotice(this.failure, {super.key});

  final AgentFailure failure;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final colors = Theme.of(context).colorScheme;
    final wait = failure.retryAfter;
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(12),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text(
              switch (failure.kind) {
                AgentFailureKind.offline => l10n.failureOffline,
                AgentFailureKind.rateLimited =>
                  wait == null
                      ? l10n.failureRateLimited
                      : l10n.failureRateLimitedFor(wait.inSeconds),
                AgentFailureKind.cutOff => l10n.failureCutOff,
                AgentFailureKind.consentRequired ||
                AgentFailureKind.server => l10n.failureServer,
              },
              style: TextStyle(
                color: colors.error,
                fontWeight: FontWeight.w700,
              ),
            ),
            for (final helpline in helplines) HelplineTile(helpline),
          ],
        ),
      ),
    );
  }
}

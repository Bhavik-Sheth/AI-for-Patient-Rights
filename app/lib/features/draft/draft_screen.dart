import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';
import 'package:uuid/uuid.dart';

import '../../app_scaffold.dart';
import '../../data/case_controller.dart';
import '../../data/draft_edit.dart';
import '../../data/models.dart';
import '../../l10n/app_localizations.dart';
import '../../placeholder_body.dart';
import '../../platform/text_export.dart';
import 'blank_controller.dart';

/// A complaint the user edits and sends themselves.
class DraftScreen extends StatelessWidget {
  const DraftScreen({super.key, required this.id});

  final String id;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final draft = CaseScope.of(context).file.drafts
        .where((draft) => draft.id == id)
        .firstOrNull;
    return AppScaffold(
      title: l10n.draftTitle,
      body: draft == null
          ? PlaceholderBody(l10n.draftMissing)
          : _Editor(draft, key: ValueKey(id)),
    );
  }
}

class _Editor extends StatefulWidget {
  const _Editor(this.draft, {super.key});

  final Draft draft;

  @override
  State<_Editor> createState() => _EditorState();
}

class _EditorState extends State<_Editor> {
  final _to = BlankController();
  final _subject = BlankController();
  final _body = BlankController();

  @override
  void dispose() {
    _to.dispose();
    _subject.dispose();
    _body.dispose();
    super.dispose();
  }

  DraftText get _typed =>
      (to: _to.text, subject: _subject.text, body: _body.text);

  int get _blanks =>
      [_to, _subject, _body].fold(0, (count, field) => count + field.blanks);

  /// Leaves the cursor alone when [field] already holds [text].
  void _show(TextEditingController field, String text) {
    if (field.text != text) field.text = text;
  }

  void _save() {
    final cases = CaseScope.of(context);
    final agent = widget.draft.text;
    // What the editing started from stays until the user picks another.
    final edit = cases.file.draftEdit(widget.draft.id);
    cases.saveDraftEdit(
      widget.draft.id,
      _typed == agent
          ? null
          : (
              text: _typed,
              from: edit?.from ?? agent,
              claimIds: edit?.claimIds ?? widget.draft.claimIds,
              withdrawn: edit?.withdrawn ?? false,
            ),
    );
  }

  /// Asks about blanks, records the tap, then hands the text to [send].
  Future<void> _approve(
    String label,
    Future<void> Function(String text) send,
  ) async {
    final l10n = AppLocalizations.of(context);
    final cases = CaseScope.of(context);
    if (_blanks > 0 && !await _sendWithBlanks()) return;
    final text =
        '${l10n.draftTo}: ${_to.text}\n'
        '${l10n.draftSubject}: ${_subject.text}\n\n'
        '${_body.text}';
    cases.addEvent(
      TimelineEvent(
        id: const Uuid().v4(),
        at: DateTime.now(),
        type: 'approval',
        text: label,
      ),
    );
    await send(text);
  }

  Future<bool> _sendWithBlanks() async {
    final l10n = AppLocalizations.of(context);
    final send = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        scrollable: true,
        title: Text(l10n.draftBlanksTitle),
        content: Text(l10n.draftBlanks(_blanks)),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context, false),
            child: Text(l10n.draftBlanksBack),
          ),
          TextButton(
            onPressed: () => Navigator.pop(context, true),
            child: Text(l10n.draftBlanksSend),
          ),
        ],
      ),
    );
    return (send ?? false) && mounted;
  }

  void _say(String message) {
    if (!mounted) return;
    ScaffoldMessenger.of(context)
        .showSnackBar(SnackBar(content: Text(message)));
  }

  Future<void> _copy(String text, String done) async {
    final failed = AppLocalizations.of(context).couldNotCopy;
    try {
      await Clipboard.setData(ClipboardData(text: text));
      _say(done);
    } on PlatformException {
      _say(failed);
    }
  }

  Future<void> _share(String text) async {
    final unavailable = AppLocalizations.of(context).shareUnavailable;
    if (await textExport.share(text, subject: _subject.text)) return;
    if (mounted) await _copy(text, unavailable);
  }

  Future<void> _download(String text) async {
    final l10n = AppLocalizations.of(context);
    final failed = l10n.couldNotSave;
    try {
      await textExport.download(l10n.complaintFileName, text);
    } catch (_) {
      _say(failed);
    }
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final cases = CaseScope.of(context);
    final agent = widget.draft.text;
    final edit = cases.file.draftEdit(widget.draft.id);
    final shown = edit?.text ?? agent;
    _show(_to, shown.to);
    _show(_subject, shown.subject);
    _show(_body, shown.body);
    final blanks = _blanks;

    Widget field(String label, TextEditingController controller, {Key? key}) =>
        Padding(
          padding: const EdgeInsets.only(bottom: 12),
          child: TextField(
            key: key,
            controller: controller,
            maxLines: null,
            onChanged: (_) => _save(),
            decoration: InputDecoration(
              labelText: label,
              border: const OutlineInputBorder(),
            ),
          ),
        );

    // Not a lazy list: the fields and buttons stay built while scrolling.
    return SingleChildScrollView(
      padding: const EdgeInsets.all(16),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          if (edit != null && (edit.from != agent || edit.withdrawn))
            Card(
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Text(l10n.draftNewVersion),
                    if (edit.withdrawn)
                      Text(
                        l10n.draftWithdrawn,
                        style: TextStyle(color: theme.colorScheme.error),
                      ),
                    const SizedBox(height: 8),
                    OutlinedButton(
                      onPressed: () =>
                          cases.saveDraftEdit(widget.draft.id, null),
                      child: Text(l10n.draftUseNew),
                    ),
                    TextButton(
                      onPressed: () => cases.saveDraftEdit(widget.draft.id, (
                        text: shown,
                        from: agent,
                        // The kept text may rest on either version's rules.
                        claimIds: {
                          ...edit.claimIds,
                          ...widget.draft.claimIds,
                        }.toList(),
                        withdrawn: false,
                      )),
                      child: Text(l10n.draftKeepMine),
                    ),
                  ],
                ),
              ),
            ),
          field(l10n.draftTo, _to),
          field(l10n.draftSubject, _subject),
          field(l10n.draftBody, _body, key: const Key('draft-body')),
          if (blanks > 0)
            Padding(
              padding: const EdgeInsets.only(bottom: 12),
              child: Text(
                l10n.draftBlanks(blanks),
                style: TextStyle(color: theme.colorScheme.error),
              ),
            ),
          FilledButton.icon(
            key: const Key('draft-share'),
            icon: const Icon(Icons.share),
            label: Text(l10n.draftShare),
            onPressed: () => _approve(l10n.approvedShare, _share),
          ),
          const SizedBox(height: 8),
          OutlinedButton.icon(
            key: const Key('draft-copy'),
            icon: const Icon(Icons.copy),
            label: Text(l10n.draftCopy),
            onPressed: () =>
                _approve(l10n.approvedCopy, (text) => _copy(text, l10n.copied)),
          ),
          const SizedBox(height: 8),
          OutlinedButton.icon(
            key: const Key('draft-download'),
            icon: const Icon(Icons.download),
            label: Text(l10n.draftDownload),
            onPressed: () => _approve(l10n.approvedDownload, _download),
          ),
          const SizedBox(height: 16),
          Text(l10n.aiNotice, style: theme.textTheme.bodySmall),
        ],
      ),
    );
  }
}

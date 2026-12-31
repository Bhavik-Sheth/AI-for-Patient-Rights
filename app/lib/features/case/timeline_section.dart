import 'dart:typed_data';

import 'package:clock/clock.dart';
import 'package:material_ui/material_ui.dart';
import 'package:uuid/uuid.dart';

import '../../data/case_controller.dart';
import '../../data/case_store.dart';
import '../../data/models.dart';
import '../../l10n/app_localizations.dart';
import '../../platform/photo_picker.dart';
import 'case_screen.dart';
import 'day_and_time.dart';

/// The evidence log: what happened and when, newest first.
class TimelineSection extends StatelessWidget {
  const TimelineSection(this.cases, {super.key});

  final CaseController cases;

  void _add(String type, {String text = '', String? name, String? photo}) =>
      cases.addEvent(
        TimelineEvent(
          id: const Uuid().v4(),
          at: clock.now(),
          type: type,
          text: text,
          staffName: name,
          photoId: photo,
        ),
      );

  Future<void> _addWords(BuildContext context, {required bool reply}) async {
    final entry = await showDialog<(String, String?)>(
      context: context,
      builder: (_) => _EntryDialog(reply: reply),
    );
    if (entry == null) return;
    final (text, name) = entry;
    _add(reply ? 'staff_reply' : 'note', text: text, name: name);
  }

  Future<void> _addPhoto(BuildContext context) async {
    final l10n = AppLocalizations.of(context);
    final messenger = ScaffoldMessenger.of(context);
    void say(String text) =>
        messenger.showSnackBar(SnackBar(content: Text(text)));
    try {
      final bytes = await pickPhoto();
      if (bytes == null) return;
      _add('photo', photo: await cases.store.savePhoto(bytes));
    } on PhotoTooLarge {
      say(l10n.photoTooLarge);
    } catch (_) {
      say(l10n.photoNotAdded);
    }
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final events = [...cases.file.timeline]
      ..sort((a, b) => b.at.compareTo(a.at));
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        SectionTitle(l10n.timelineTitle),
        Wrap(
          spacing: 8,
          runSpacing: 8,
          children: [
            FilledButton.icon(
              icon: const Icon(Icons.record_voice_over_outlined),
              label: Text(l10n.addStaffReply),
              onPressed: () => _addWords(context, reply: true),
            ),
            OutlinedButton.icon(
              icon: const Icon(Icons.edit_note),
              label: Text(l10n.addNote),
              onPressed: () => _addWords(context, reply: false),
            ),
            OutlinedButton.icon(
              icon: const Icon(Icons.add_a_photo_outlined),
              label: Text(l10n.addPhoto),
              onPressed: () => _addPhoto(context),
            ),
          ],
        ),
        const SizedBox(height: 12),
        if (events.isEmpty) Text(l10n.timelineEmpty),
        for (final event in events)
          _EventCard(event, cases, key: ValueKey(event.id)),
      ],
    );
  }
}

class _EventCard extends StatelessWidget {
  const _EventCard(this.event, this.cases, {super.key});

  final TimelineEvent event;
  final CaseController cases;

  static const _icons = {
    'note': Icons.edit_note,
    'staff_reply': Icons.record_voice_over_outlined,
    'photo': Icons.photo_outlined,
    'approval': Icons.check_circle_outline,
    'timer': Icons.timer_outlined,
  };

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final name = event.staffName;
    final photo = event.photoId;
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Row(
              children: [
                Icon(_icons[event.type] ?? Icons.info_outline),
                const SizedBox(width: 8),
                Expanded(
                  child: Text(
                    name == null
                        ? l10n.eventType(event.type)
                        : l10n.staffReplyFrom(name),
                    style: theme.textTheme.titleMedium,
                  ),
                ),
              ],
            ),
            Text(
              dayAndTime(context, event.at),
              style: theme.textTheme.bodySmall,
            ),
            if (event.text.isNotEmpty) Text(event.text),
            if (photo != null) _Photo(photo, cases, key: ValueKey(photo)),
          ],
        ),
      ),
    );
  }
}

class _Photo extends StatefulWidget {
  const _Photo(this.id, this.cases, {super.key});

  final String id;
  final CaseController cases;

  @override
  State<_Photo> createState() => _PhotoState();
}

class _PhotoState extends State<_Photo> {
  /// Read once, not on every rebuild.
  late final Future<Uint8List?> _bytes = widget.cases.photo(widget.id);

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final unreadable = Text(l10n.photoUnreadable);
    return Padding(
      padding: const EdgeInsets.only(top: 8),
      child: FutureBuilder(
        future: _bytes,
        builder: (context, snapshot) {
          if (snapshot.connectionState != ConnectionState.done) {
            return const SizedBox(height: 200);
          }
          final bytes = snapshot.data;
          if (bytes == null) return unreadable;
          return Image.memory(
            bytes,
            height: 200,
            fit: BoxFit.contain,
            semanticLabel: l10n.eventType('photo'),
            errorBuilder: (_, _, _) => unreadable,
          );
        },
      ),
    );
  }
}

/// Returns the words and, for a staff reply, the name if one was typed.
class _EntryDialog extends StatefulWidget {
  const _EntryDialog({required this.reply});

  final bool reply;

  @override
  State<_EntryDialog> createState() => _EntryDialogState();
}

class _EntryDialogState extends State<_EntryDialog> {
  final _text = TextEditingController();
  final _name = TextEditingController();

  @override
  void dispose() {
    _text.dispose();
    _name.dispose();
    super.dispose();
  }

  void _save() {
    final text = _text.text.trim();
    if (text.isEmpty) return;
    final name = _name.text.trim();
    Navigator.pop(context, (text, name.isEmpty ? null : name));
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final material = MaterialLocalizations.of(context);
    return AlertDialog(
      scrollable: true,
      title: Text(widget.reply ? l10n.addStaffReply : l10n.addNote),
      content: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          if (widget.reply)
            TextField(
              key: const Key('event-name'),
              controller: _name,
              textCapitalization: TextCapitalization.words,
              decoration: InputDecoration(labelText: l10n.staffName),
            ),
          TextField(
            key: const Key('event-text'),
            controller: _text,
            minLines: 2,
            maxLines: 5,
            decoration: InputDecoration(
              labelText: widget.reply ? l10n.whatWasSaid : l10n.noteText,
            ),
          ),
        ],
      ),
      actions: [
        TextButton(
          onPressed: () => Navigator.pop(context),
          child: Text(material.cancelButtonLabel),
        ),
        FilledButton(onPressed: _save, child: Text(material.saveButtonLabel)),
      ],
    );
  }
}

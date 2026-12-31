import 'package:clock/clock.dart';
import 'package:material_ui/material_ui.dart';

import '../../data/case_controller.dart';
import '../../data/models.dart';
import '../../data/timers.dart';
import '../../l10n/app_localizations.dart';
import '../../platform/notifier.dart';

enum _Start { justNow, pick, dontKnow }

/// Asks when the clock started and starts the timer [action] offers. Call it
/// from the tap on "Start timer": a browser allows the question about notices
/// only then.
Future<void> askAndStartTimer(BuildContext context, AgentAction action) async {
  final l10n = AppLocalizations.of(context);
  final cases = CaseScope.of(context);
  final messenger = ScaffoldMessenger.of(context);
  // Not awaited here: an unanswered browser prompt must not hold up the timer.
  final allowed = notifier.requestPermission().catchError((Object _) => false);
  final question = action.payload['ask_start'];

  final answer = await showDialog<_Start>(
    context: context,
    builder: (context) {
      Widget option(_Start value, String label) => SimpleDialogOption(
        padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 16),
        onPressed: () => Navigator.pop(context, value),
        child: Text(label),
      );
      return SimpleDialog(
        title: Text(
          question is Json
              ? LText.fromJson(question).of(cases.language)
              : l10n.askStart,
        ),
        children: [
          option(_Start.justNow, l10n.justNow),
          option(_Start.pick, l10n.chooseDateTime),
          option(_Start.dontKnow, l10n.dontKnow),
        ],
      );
    },
  );
  if (answer == null || !context.mounted) return;

  final DateTime? start;
  switch (answer) {
    case _Start.justNow:
      start = clock.now();
    case _Start.pick:
      start = await pickPastTime(context);
    case _Start.dontKnow:
      await _sayWhomToAsk(context, cases);
      return;
  }
  if (start == null) return;
  if (start.isAfter(clock.now())) {
    messenger.showSnackBar(SnackBar(content: Text(l10n.futureStart)));
    return;
  }
  if (startTimer(cases, action, start) == null) return;
  if (!await allowed) {
    messenger.showSnackBar(SnackBar(content: Text(l10n.notificationsOff)));
  }
}

/// Asks for a date and a time, in the device's zone. Null if either is
/// cancelled. The time can still be later today than now.
Future<DateTime?> pickPastTime(BuildContext context) async {
  final now = clock.now();
  final day = await showDatePicker(
    context: context,
    initialDate: now,
    currentDate: now,
    firstDate: DateTime(now.year - 5),
    lastDate: now,
  );
  if (day == null || !context.mounted) return null;
  final time = await showTimePicker(
    context: context,
    initialTime: TimeOfDay.fromDateTime(now),
  );
  if (time == null) return null;
  return DateTime(day.year, day.month, day.day, time.hour, time.minute);
}

/// No timer on a guess. The first person on the ladder has the time.
Future<void> _sayWhomToAsk(BuildContext context, CaseController cases) {
  final l10n = AppLocalizations.of(context);
  final ladder = [...cases.file.ladder]
    ..sort((a, b) => a.order.compareTo(b.order));
  final who = ladder.firstOrNull?.who.of(cases.language) ?? l10n.theDesk;
  return showDialog<void>(
    context: context,
    builder: (context) => AlertDialog(
      scrollable: true,
      content: Text(l10n.askWhom(who)),
      actions: [
        TextButton(
          onPressed: () => Navigator.pop(context),
          child: Text(MaterialLocalizations.of(context).okButtonLabel),
        ),
      ],
    ),
  );
}

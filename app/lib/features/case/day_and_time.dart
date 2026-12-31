import 'package:material_ui/material_ui.dart';

/// For example `Thu, Dec 31, 10:05 AM`, in the device's own time zone.
String dayAndTime(BuildContext context, DateTime time) {
  final local = time.toLocal();
  final day = MaterialLocalizations.of(context).formatMediumDate(local);
  return '$day, ${TimeOfDay.fromDateTime(local).format(context)}';
}

/// A source's `yyyy-MM-dd` date as the language writes it, for example
/// `Dec 31, 2026`. Anything else is shown as it came.
String checkedDate(BuildContext context, String day) {
  final date = DateTime.tryParse(day);
  return date == null
      ? day
      : MaterialLocalizations.of(context).formatShortDate(date);
}

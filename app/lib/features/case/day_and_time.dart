import 'package:material_ui/material_ui.dart';

/// For example `Thu, Dec 31, 10:05 AM`, in the device's own time zone.
String dayAndTime(BuildContext context, DateTime time) {
  final local = time.toLocal();
  final day = MaterialLocalizations.of(context).formatMediumDate(local);
  return '$day, ${TimeOfDay.fromDateTime(local).format(context)}';
}

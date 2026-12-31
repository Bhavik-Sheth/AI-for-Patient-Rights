import 'package:flutter/services.dart';
import 'package:flutter_local_notifications/flutter_local_notifications.dart';
import 'package:timezone/timezone.dart' as tz;

import 'notifier.dart';

Notifier createNotifier() => _LocalNotifier();

/// The phone shows the notice even when the app is closed. The manifest and
/// Gradle settings it needs come with the Android task.
class _LocalNotifier implements Notifier {
  final _plugin = FlutterLocalNotificationsPlugin();
  late final Future<void> _ready = _plugin.initialize(
    settings: const InitializationSettings(
      android: AndroidInitializationSettings('@mipmap/ic_launcher'),
    ),
  );

  /// Android wants a number. The same ID must give the same one after a
  /// restart.
  int _number(String id) =>
      id.codeUnits.fold(0, (hash, unit) => (hash * 31 + unit) & 0x7fffffff);

  @override
  Future<bool> requestPermission() async {
    try {
      await _ready;
      final android = _plugin
          .resolvePlatformSpecificImplementation<
            AndroidFlutterLocalNotificationsPlugin
          >();
      return await android?.requestNotificationsPermission() ?? false;
    } catch (_) {
      return false;
    }
  }

  @override
  Future<void> schedule(
    String id,
    DateTime due,
    String title,
    String body, {
    required String channel,
  }) async {
    Future<void> at(AndroidScheduleMode mode) => _plugin.zonedSchedule(
      id: _number(id),
      title: title,
      body: body,
      scheduledDate: tz.TZDateTime.from(due, tz.UTC),
      notificationDetails: NotificationDetails(
        android: AndroidNotificationDetails(
          'timers',
          channel,
          importance: Importance.max,
          priority: Priority.high,
        ),
      ),
      androidScheduleMode: mode,
    );

    try {
      await _ready;
      try {
        await at(AndroidScheduleMode.exactAllowWhileIdle);
      } on PlatformException {
        // Exact alarms are not allowed: the notice may come late.
        await at(AndroidScheduleMode.inexactAllowWhileIdle);
      }
    } catch (_) {
      // The countdown in the app still runs.
    }
  }

  @override
  Future<void> cancel(String id) async {
    try {
      await _ready;
      await _plugin.cancel(id: _number(id));
    } catch (_) {
      // Nothing to cancel.
    }
  }
}

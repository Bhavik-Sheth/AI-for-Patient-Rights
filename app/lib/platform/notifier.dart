import 'notifier_local.dart'
    if (dart.library.js_interop) 'notifier_web.dart'
    as platform;

/// Notices for timers that run out.
abstract class Notifier {
  /// Call from a tap: a browser asks only then. False if notices are off.
  Future<bool> requestPermission();

  /// Shows a notice at [due]. The same [id] replaces the earlier one.
  /// [channel] is the name the phone's settings give these notices.
  Future<void> schedule(
    String id,
    DateTime due,
    String title,
    String body, {
    required String channel,
  });
  Future<void> cancel(String id);
}

/// Tests replace this.
Notifier notifier = platform.createNotifier();

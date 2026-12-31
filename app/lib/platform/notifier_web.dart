import 'dart:async';
import 'dart:js_interop';

import 'package:clock/clock.dart';
import 'package:web/web.dart' as web;

import 'notifier.dart';

Notifier createNotifier() => _WebNotifier();

/// A browser cannot schedule a notification, so a timer in the page shows it.
/// Nothing is shown once the tab is closed.
class _WebNotifier implements Notifier {
  final _waiting = <String, Timer>{};

  @override
  Future<bool> requestPermission() async {
    try {
      final answer = await web.Notification.requestPermission().toDart;
      return answer.toDart == 'granted';
    } catch (_) {
      return false; // This browser has no notifications.
    }
  }

  @override
  Future<void> schedule(
    String id,
    DateTime due,
    String title,
    String body,
  ) async {
    await cancel(id);
    _waiting[id] = Timer(due.difference(clock.now()), () {
      _waiting.remove(id);
      try {
        if (web.Notification.permission == 'granted') {
          web.Notification(title, web.NotificationOptions(body: body, tag: id));
        }
      } catch (_) {
        // Some phones' browsers allow no notice from a page.
      }
    });
  }

  @override
  Future<void> cancel(String id) async => _waiting.remove(id)?.cancel();
}

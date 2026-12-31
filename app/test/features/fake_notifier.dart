import 'package:arogyaone/platform/notifier.dart';

class FakeNotifier implements Notifier {
  var requests = 0;
  var granted = true;
  final scheduled = <String, (DateTime, String, String)>{};
  final cancelled = <String>[];

  @override
  Future<bool> requestPermission() async {
    requests++;
    return granted;
  }

  @override
  Future<void> schedule(
    String id,
    DateTime due,
    String title,
    String body, {
    required String channel,
  }) async => scheduled[id] = (due, title, body);

  @override
  Future<void> cancel(String id) async {
    cancelled.add(id);
    scheduled.remove(id);
  }
}

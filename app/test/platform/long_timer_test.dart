import 'dart:async';

import 'package:arogyaone/platform/long_timer.dart';
import 'package:clock/clock.dart';
import 'package:flutter_test/flutter_test.dart';

/// A browser's timer holds no more than this; a longer one fires at once.
const browserLimit = Duration(milliseconds: 0x7fffffff);

/// Runs [body] and records how long each timer in it was set for.
R recording<R>(List<Duration> waits, R Function() body) => runZoned(
  body,
  zoneSpecification: ZoneSpecification(
    createTimer: (self, parent, zone, duration, callback) {
      waits.add(duration);
      return parent.createTimer(zone, duration, callback);
    },
  ),
);

void main() {
  testWidgets('a wait beyond the browser limit is made of shorter ones', (
    tester,
  ) async {
    final waits = <Duration>[];
    var fired = 0;
    recording(
      waits,
      () => LongTimer(clock.now().add(const Duration(days: 60)), () => fired++),
    );
    await tester.pump(const Duration(days: 59));
    expect(fired, 0);
    await tester.pump(const Duration(days: 1));
    expect(fired, 1);
    expect(waits.length, greaterThan(1));
    expect(waits.where((wait) => wait > browserLimit), isEmpty);
  });

  testWidgets('cancel stops it after it has re-armed', (tester) async {
    var fired = 0;
    final timer = LongTimer(
      clock.now().add(const Duration(days: 60)),
      () => fired++,
    );
    await tester.pump(const Duration(days: 30));
    timer.cancel();
    await tester.pump(const Duration(days: 40));
    expect(fired, 0);
  });
}

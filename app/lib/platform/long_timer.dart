import 'dart:async';

import 'package:clock/clock.dart';

/// Calls [then] at [due], however far off. A browser's timer holds only about
/// 24.8 days and fires at once if given more, so a long wait is made of parts.
class LongTimer {
  LongTimer(this.due, this.then) {
    _wait();
  }

  static const _longest = Duration(days: 24);

  final DateTime due;
  final void Function() then;
  late Timer _part;

  void _wait() {
    final left = due.difference(clock.now());
    _part = left > _longest ? Timer(_longest, _wait) : Timer(left, then);
  }

  void cancel() => _part.cancel();
}

import 'dart:math' as math;

import 'package:flutter_test/flutter_test.dart';
import 'package:stratawatch/data/live_repository.dart';
import 'package:stratawatch/state/providers.dart';

class _QueueSource implements LiveSource {
  _QueueSource(this.readings);

  final List<LiveReading> readings;
  int _index = 0;

  @override
  Future<LiveReading> fetchLatest(String baseUrl) async {
    final reading = readings[math.min(_index, readings.length - 1)];
    _index++;
    return reading;
  }
}

Future<void> _flush() async {
  await Future<void>.delayed(Duration.zero);
  await Future<void>.delayed(Duration.zero);
}

void main() {
  test('alert fires on transition into warning/critical only', () async {
    final notifier = LiveNotifier(
      _QueueSource(const [
        LiveReading(status: 'NORMAL', score: 0.1, threshold: 0.9),
        LiveReading(status: 'WATCH', score: 0.95, threshold: 0.9),
        LiveReading(status: 'WATCH', score: 0.95, threshold: 0.9),
        LiveReading(status: 'WATCH', score: 1.4, threshold: 0.9),
      ]),
      null,
      'http://127.0.0.1:8080',
    );
    addTearDown(notifier.dispose);

    notifier.setActive(true);
    await _flush();
    expect(notifier.state.alert, isNull);

    await notifier.pollNow();
    final warningAlert = notifier.state.alert;
    expect(warningAlert?.health, LiveHealth.warning);

    await notifier.pollNow();
    expect(notifier.state.alert, same(warningAlert));

    notifier.ackAlert();
    expect(notifier.state.alert, isNull);

    await notifier.pollNow();
    expect(notifier.state.alert?.health, LiveHealth.critical);
  });

  test('stress: 200 alternating polls keep alert state consistent', () async {
    const ok = LiveReading(status: 'NORMAL', score: 0.1, threshold: 0.9);
    const warn = LiveReading(status: 'WATCH', score: 0.95, threshold: 0.9);
    final readings = List.generate(
      200,
      (i) => i.isEven ? ok : warn,
    );
    final notifier = LiveNotifier(
      _QueueSource(readings),
      null,
      'http://127.0.0.1:8080',
    );
    addTearDown(notifier.dispose);

    notifier.setActive(true);
    await _flush(); // consumes readings[0] (ok)
    var alertsSeen = 0;
    LiveAlert? previous;
    for (var i = 1; i < 200; i++) {
      await notifier.pollNow();
      final alert = notifier.state.alert;
      if (alert != null && alert != previous) alertsSeen++;
      previous = alert;
      if (i.isOdd) {
        expect(alert?.health, LiveHealth.warning, reason: 'poll $i');
      } else {
        expect(alert?.health, LiveHealth.warning, reason: 'poll $i');
        notifier.ackAlert();
      }
    }
    // One warning transition per ok->warn cycle after the first.
    expect(alertsSeen, greaterThan(50));
  });
}

import 'dart:convert';
import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:stratawatch/data/live_repository.dart';

void main() {
  group('LiveReading.fromJson', () {
    test('parses a waiting payload', () {
      final reading = LiveReading.fromJson({
        'status': 'WAITING',
        'score': null,
        'threshold': null,
        'piezo_raw': null,
        'piezo_reported_peak_frequency': null,
      });
      expect(reading.status, 'WAITING');
      expect(reading.score, isNull);
      expect(reading.updatedAtUnixS, isNull);
    });

    test('parses waveform series', () {
      final reading = LiveReading.fromJson({
        'status': 'NORMAL',
        'score': 0.1,
        'threshold': 0.9,
        'waveform': {
          'ax': [0.0, 1.5, -2.0],
          'ay': [0.1, 0.2],
          'az': ['bad'],
        },
      });
      expect(reading.waveformAx, [0.0, 1.5, -2.0]);
      expect(reading.waveformAy, [0.1, 0.2]);
      expect(reading.waveformAz, isNull);
    });

    test('parses supabase status code', () {
      final reading = LiveReading.fromJson({'status': 2, 'score': null});
      expect(reading.statusCode, 2);
      final invalid = LiveReading.fromJson({'status': 9});
      expect(invalid.statusCode, isNull);
    });

    test('parses numeric fields and timestamp', () {
      final reading = LiveReading.fromJson({
        'status': 'NORMAL',
        'score': 0.25,
        'threshold': 0.5,
        'piezo_raw': 1234,
        'piezo_reported_peak_frequency': 145.5,
        'updated_at_unix_s': 1765536000,
      });
      expect(reading.score, 0.25);
      expect(reading.threshold, 0.5);
      expect(reading.piezoRaw, 1234);
      expect(reading.piezoPeakFrequency, 145.5);
      expect(reading.updatedAtUnixS, 1765536000);
    });
  });

  group('healthForReading', () {
    LiveReading reading(String status, double? score, double? threshold) =>
        LiveReading(status: status, score: score, threshold: threshold);

    test('maps score vs threshold to OK/WARNING/CRITICAL', () {
      expect(healthForReading(reading('NORMAL', 0.1, 0.9)), LiveHealth.ok);
      expect(
        healthForReading(reading('NORMAL', 0.95, 0.9)),
        LiveHealth.warning,
      );
      expect(healthForReading(reading('WATCH', 0.95, 0.9)), LiveHealth.warning);
      expect(healthForReading(reading('WATCH', 1.4, 0.9)), LiveHealth.critical);
      expect(
        healthForReading(reading('WAITING', null, null)),
        LiveHealth.unknown,
      );
      expect(healthForReading(null), LiveHealth.unknown);
    });
  });

  group('readingFromSupabaseRows', () {
    test('waveform is chronological, latest row drives fields', () {
      final reading = readingFromSupabaseRows([
        {
          'ax': 3.0,
          'ay': 6.0,
          'az': 9.0,
          'piezo': 30.0,
          'status': 2,
          'created_at': '2026-12-12T00:00:03Z',
        },
        {
          'ax': 2.0,
          'ay': 5.0,
          'az': 8.0,
          'piezo': 20.0,
          'status': 1,
          'created_at': '2026-12-12T00:00:02Z',
        },
        {
          'ax': 1.0,
          'ay': 4.0,
          'az': 7.0,
          'piezo': 10.0,
          'status': 1,
          'created_at': '2026-12-12T00:00:01Z',
        },
      ]);
      expect(reading.waveformAx, [1.0, 2.0, 3.0]);
      expect(reading.waveformAy, [4.0, 5.0, 6.0]);
      expect(reading.piezoRaw, 30.0);
      expect(reading.statusCode, 2);
      expect(reading.status, 'WATCH');
      expect(healthForReading(reading), LiveHealth.warning);
    });

    test('empty rows give WAITING with no waveform', () {
      final reading = readingFromSupabaseRows([]);
      expect(reading.status, 'WAITING');
      expect(reading.waveformAx, isNull);
    });
  });

  group('mergeReadings', () {
    test('supabase supplies waveform/status, backend supplies score', () {
      final merged = mergeReadings(
        const LiveReading(status: 'NORMAL', score: 0.1, threshold: 0.9),
        const LiveReading(
          status: 'WATCH',
          statusCode: 2,
          waveformAx: [1.0, 2.0],
        ),
      );
      expect(merged.score, 0.1);
      expect(merged.threshold, 0.9);
      expect(merged.waveformAx, [1.0, 2.0]);
      expect(merged.statusCode, 2);
      // Score bands take precedence over the status code.
      expect(healthForReading(merged), LiveHealth.ok);
    });
  });

  group('HttpLiveSource', () {
    late HttpServer server;

    setUp(() async {
      server = await HttpServer.bind(InternetAddress.loopbackIPv4, 0);
      server.listen((request) async {
        if (request.uri.path == '/v1/live/latest') {
          request.response
            ..headers.contentType = ContentType.json
            ..write(jsonEncode({'status': 'WATCH', 'score': 0.9}));
        } else {
          request.response.statusCode = 404;
        }
        await request.response.close();
      });
    });

    tearDown(() async {
      await server.close(force: true);
    });

    test('fetches latest reading from a valid base URL', () async {
      final source = HttpLiveSource();
      final reading = await source.fetchLatest(
        'http://127.0.0.1:${server.port}',
      );
      expect(reading.status, 'WATCH');
      expect(reading.score, 0.9);
    });

    test('rejects an invalid base URL', () async {
      final source = HttpLiveSource();
      expect(() => source.fetchLatest('not a url'), throwsFormatException);
    });
  });
}

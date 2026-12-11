import 'dart:async';
import 'dart:convert';
import 'dart:io';

/// Latest live-demo window returned by `GET /v1/live/latest`
/// (served by `live_esp32.py --serve`, or the demo API's WAITING state).
/// Display health derived from a reading's score vs threshold.
/// The model itself is binary (NORMAL/WATCH); these bands are display
/// mapping only: CRITICAL when score reaches 1.5x the threshold.
enum LiveHealth { ok, warning, critical, unknown }

extension LiveHealthLabel on LiveHealth {
  String get label => switch (this) {
    LiveHealth.ok => 'OK',
    LiveHealth.warning => 'WARNING',
    LiveHealth.critical => 'CRITICAL',
    LiveHealth.unknown => 'No live data',
  };
}

LiveHealth healthForReading(LiveReading? reading) {
  final score = reading?.score;
  final threshold = reading?.threshold;
  if (reading == null || score == null || threshold == null) {
    return LiveHealth.unknown;
  }
  if (score >= threshold * 1.5) return LiveHealth.critical;
  if (reading.status == 'WATCH' || score >= threshold) {
    return LiveHealth.warning;
  }
  return LiveHealth.ok;
}

class LiveReading {
  const LiveReading({
    required this.status,
    this.score,
    this.threshold,
    this.piezoRaw,
    this.piezoPeakFrequency,
    this.linearAcceleration,
    this.bufferCount,
    this.serialDeliveryRateHz,
    this.updatedAtUnixS,
    this.waveformAx,
    this.waveformAy,
    this.waveformAz,
  });

  factory LiveReading.fromJson(Map<String, dynamic> json) {
    double? numValue(Object? value) => value is num
        ? value.toDouble()
        : (value is String ? double.tryParse(value) : null);
    List<double>? series(Object? value) {
      if (value is! List) return null;
      final parsed = value.map(numValue).whereType<double>().toList();
      return parsed.length >= 2 ? parsed : null;
    }

    final updated = numValue(json['updated_at_unix_s']);
    final rawAcceleration = json['linear_acceleration'];
    final acceleration = rawAcceleration is List
        ? rawAcceleration.map(numValue).whereType<double>().toList()
        : null;
    final waveform = json['waveform'];
    return LiveReading(
      status: json['status']?.toString() ?? 'WAITING',
      score: numValue(json['score']),
      threshold: numValue(json['threshold']),
      piezoRaw: numValue(json['piezo_raw']),
      piezoPeakFrequency: numValue(json['piezo_reported_peak_frequency']),
      linearAcceleration: acceleration?.length == 3 ? acceleration : null,
      bufferCount: (json['buffer_count'] as num?)?.toInt(),
      serialDeliveryRateHz: numValue(json['serial_delivery_rate_hz']),
      updatedAtUnixS: updated?.round(),
      waveformAx: waveform is Map ? series(waveform['ax']) : null,
      waveformAy: waveform is Map ? series(waveform['ay']) : null,
      waveformAz: waveform is Map ? series(waveform['az']) : null,
    );
  }

  final String status;
  final double? score;
  final double? threshold;
  final double? piezoRaw;
  final double? piezoPeakFrequency;
  final List<double>? linearAcceleration;
  final int? bufferCount;
  final double? serialDeliveryRateHz;
  final int? updatedAtUnixS;

  /// Downsampled ax/ay/az history from the serving backend, when present.
  final List<double>? waveformAx;
  final List<double>? waveformAy;
  final List<double>? waveformAz;
}

class LiveApiException implements Exception {
  const LiveApiException(this.message);

  final String message;

  @override
  String toString() => message;
}

/// Boundary to the live-demo HTTP endpoint. The widget layer never
/// talks HTTP itself.
abstract class LiveSource {
  Future<LiveReading> fetchLatest(String baseUrl);
}

class HttpLiveSource implements LiveSource {
  static const _timeout = Duration(seconds: 3);

  @override
  Future<LiveReading> fetchLatest(String baseUrl) async {
    final base = Uri.tryParse(baseUrl);
    if (base == null ||
        !(base.scheme == 'http' || base.scheme == 'https') ||
        base.host.isEmpty) {
      throw const FormatException('Enter a valid http address.');
    }
    final uri = base.replace(path: '/v1/live/latest');
    final client = HttpClient()..connectionTimeout = _timeout;
    try {
      final request = await client.getUrl(uri).timeout(_timeout);
      final response = await request.close().timeout(_timeout);
      final body = await response.transform(utf8.decoder).join();
      if (response.statusCode != 200) {
        throw LiveApiException('HTTP ${response.statusCode}');
      }
      final decoded = jsonDecode(body);
      if (decoded is! Map<String, dynamic>) {
        throw const FormatException('Unexpected response from the API.');
      }
      return LiveReading.fromJson(decoded);
    } on FormatException {
      rethrow;
    } on LiveApiException {
      rethrow;
    } catch (_) {
      throw const LiveApiException('Could not reach the laptop API.');
    } finally {
      client.close(force: true);
    }
  }
}

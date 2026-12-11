import 'dart:async';
import 'dart:convert';
import 'dart:io';

/// Latest live-demo window returned by `GET /v1/live/latest`
/// (served by `live_esp32.py --serve`, or the demo API's WAITING state).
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
  });

  factory LiveReading.fromJson(Map<String, dynamic> json) {
    double? numValue(Object? value) => value is num
        ? value.toDouble()
        : (value is String ? double.tryParse(value) : null);
    final updated = numValue(json['updated_at_unix_s']);
    final rawAcceleration = json['linear_acceleration'];
    final acceleration = rawAcceleration is List
        ? rawAcceleration.map(numValue).whereType<double>().toList()
        : null;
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

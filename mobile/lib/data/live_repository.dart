import 'dart:async';
import 'dart:convert';
import 'dart:io';

/// Latest live-demo window returned by `GET /v1/live/latest`
/// (served by `live_esp32.py --serve`, or the demo API's WAITING state).
/// Display health. The model itself is binary (NORMAL/WATCH), so the
/// three bands are display mapping of score vs threshold (CRITICAL at
/// 1.5x threshold). When no score is present, a Supabase status code
/// wins: 1 = OK, 2 = Warning, 3 = Critical.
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
  if (reading == null) return LiveHealth.unknown;
  final score = reading.score;
  final threshold = reading.threshold;
  if (score != null && threshold != null) {
    if (score >= threshold * 1.5) return LiveHealth.critical;
    if (reading.status == 'WATCH' || score >= threshold) {
      return LiveHealth.warning;
    }
    return LiveHealth.ok;
  }
  return switch (reading.statusCode) {
    1 => LiveHealth.ok,
    2 => LiveHealth.warning,
    3 => LiveHealth.critical,
    _ => LiveHealth.unknown,
  };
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
    this.statusCode,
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
      statusCode: _statusCode(json['status'] ?? json['status_code']),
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

  /// Supabase status code: 1 = OK, 2 = Warning, 3 = Critical.
  final int? statusCode;
}

int? _statusCode(Object? value) {
  final code = value is num ? value.toInt() : int.tryParse('$value');
  return (code != null && code >= 1 && code <= 3) ? code : null;
}

/// Build a reading from Supabase `sensor_readings` rows ordered newest
/// first (as returned by PostgREST `order=created_at.desc`).
LiveReading readingFromSupabaseRows(List<dynamic> rowsJson) {
  double? numValue(Object? value) => value is num
      ? value.toDouble()
      : (value is String ? double.tryParse(value) : null);
  final rows = rowsJson.whereType<Map<String, dynamic>>().toList();
  if (rows.isEmpty) return const LiveReading(status: 'WAITING');

  final chronological = rows.reversed.toList();
  List<double>? axis(String key) {
    final values = chronological
        .map((r) => numValue(r[key]))
        .whereType<double>()
        .toList();
    return values.length >= 2 ? values : null;
  }

  final latest = rows.first;
  final createdAt = latest['created_at']?.toString();
  final parsedTime = createdAt == null ? null : DateTime.tryParse(createdAt);
  final code = _statusCode(latest['status']);
  return LiveReading(
    status: switch (code) {
      1 => 'NORMAL',
      2 => 'WATCH',
      3 => 'CRITICAL',
      _ => 'WAITING',
    },
    score: numValue(latest['score']),
    threshold: numValue(latest['threshold']),
    piezoRaw: numValue(latest['piezo']),
    linearAcceleration:
        [
              numValue(latest['ax']),
              numValue(latest['ay']),
              numValue(latest['az']),
            ].whereType<double>().length ==
            3
        ? [
            numValue(latest['ax'])!,
            numValue(latest['ay'])!,
            numValue(latest['az'])!,
          ]
        : null,
    updatedAtUnixS: parsedTime?.millisecondsSinceEpoch != null
        ? parsedTime!.millisecondsSinceEpoch ~/ 1000
        : null,
    waveformAx: axis('ax'),
    waveformAy: axis('ay'),
    waveformAz: axis('az'),
    statusCode: code,
  );
}

/// Merge backend-model and Supabase readings: Supabase supplies the
/// waveform/status code/latest sensor values; the backend supplies
/// model score/threshold when present.
LiveReading mergeReadings(LiveReading? backend, LiveReading? supabase) {
  if (backend == null) return supabase!;
  if (supabase == null) return backend;
  return LiveReading(
    status: backend.status,
    score: backend.score ?? supabase.score,
    threshold: backend.threshold ?? supabase.threshold,
    piezoRaw: supabase.piezoRaw ?? backend.piezoRaw,
    piezoPeakFrequency: backend.piezoPeakFrequency,
    linearAcceleration:
        supabase.linearAcceleration ?? backend.linearAcceleration,
    bufferCount: backend.bufferCount,
    serialDeliveryRateHz: backend.serialDeliveryRateHz,
    updatedAtUnixS: supabase.updatedAtUnixS ?? backend.updatedAtUnixS,
    waveformAx: supabase.waveformAx ?? backend.waveformAx,
    waveformAy: supabase.waveformAy ?? backend.waveformAy,
    waveformAz: supabase.waveformAz ?? backend.waveformAz,
    statusCode: supabase.statusCode ?? backend.statusCode,
  );
}

/// Alert raised when health transitions into WARNING or CRITICAL.
class LiveAlert {
  const LiveAlert({
    required this.health,
    required this.statusCode,
    required this.occurredAt,
  });

  final LiveHealth health;
  final int? statusCode;
  final DateTime occurredAt;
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

/// Reads the latest sensor rows from Supabase PostgREST using the
/// publishable anon key (RLS-protected). The Postgres password is
/// never used by, or shipped in, the app.
class SupabaseLiveSource implements LiveSource {
  const SupabaseLiveSource(this.baseUrl, this.anonKey);

  final String baseUrl;
  final String anonKey;

  static const _timeout = Duration(seconds: 5);

  @override
  Future<LiveReading> fetchLatest(String ignored) async {
    final uri = Uri.parse(
      '${baseUrl.replaceAll(RegExp(r'/+$'), '')}/rest/v1/sensor_readings'
      '?select=pitch,roll,yaw,ax,ay,az,piezo,status,created_at'
      '&order=created_at.desc&limit=120',
    );
    final client = HttpClient()..connectionTimeout = _timeout;
    try {
      final request = await client.getUrl(uri).timeout(_timeout);
      request.headers
        ..set('apikey', anonKey)
        ..set('Authorization', 'Bearer $anonKey')
        ..set('Accept', 'application/json');
      final response = await request.close().timeout(_timeout);
      final body = await response.transform(utf8.decoder).join();
      if (response.statusCode != 200) {
        throw LiveApiException('Supabase HTTP ${response.statusCode}');
      }
      final decoded = jsonDecode(body);
      if (decoded is! List) {
        throw const FormatException('Unexpected response from Supabase.');
      }
      final rows = decoded
          .whereType<Map>()
          .map((row) => row.cast<String, dynamic>())
          .toList();
      return readingFromSupabaseRows(rows);
    } on FormatException {
      rethrow;
    } on LiveApiException {
      rethrow;
    } catch (_) {
      throw const LiveApiException('Could not reach Supabase.');
    } finally {
      client.close(force: true);
    }
  }
}

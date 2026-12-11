import 'dart:async';
import 'dart:io';

import 'package:drift/drift.dart';

import 'database.dart';
import 'models.dart';

/// Optional demo API location, e.g.
/// `--dart-define=API_BASE_URL=http://10.0.2.2:8080` (Android emulator).
const apiBaseUrl = String.fromEnvironment('API_BASE_URL');

/// Boundary between the UI and any real sensor gateway.
///
/// Today the only implementation is [DemoProbeSource]. A future field
/// gateway (verified hardware protocol, network service, ...) implements
/// this same interface; widgets and providers do not change.
abstract class ProbeSource {
  Future<List<Probe>> fetchProbes();

  /// Best-effort reachability check of the optional API (`GET /health`).
  /// Returns false when no base URL is configured. This never fabricates
  /// readings: the demo API returns no probe readings at all.
  Future<bool> checkApiHealth();
}

/// Concept/demo probes matching the Figma reference screens.
///
/// These are design placeholders (the repository has no live sensor feed,
/// no route-geometry API and no verified sensor protocol), so every value
/// must be presented as demo/concept data in the UI.
class DemoProbeSource implements ProbeSource {
  const DemoProbeSource(this.baseUrl);

  final String baseUrl;

  static const demoProbes = <Probe>[
    Probe(
      id: 'p01',
      code: 'P-01',
      name: 'North Face',
      location: 'North access spur',
      mapX: 48,
      mapY: 548,
    ),
    Probe(
      id: 'p02',
      code: 'P-02',
      name: 'East Wall',
      location: 'East gallery approach',
      mapX: 208,
      mapY: 252,
    ),
    Probe(
      id: 'p03',
      code: 'P-03',
      name: 'Lower Drift',
      location: 'Lower drift spur',
      mapX: 320,
      mapY: 72,
    ),
  ];

  @override
  Future<List<Probe>> fetchProbes() async => demoProbes;

  @override
  Future<bool> checkApiHealth() async {
    if (baseUrl.isEmpty) return false;
    final client = HttpClient()..connectionTimeout = const Duration(seconds: 3);
    try {
      final uri = Uri.parse(baseUrl).replace(path: '/health');
      final request = await client
          .getUrl(uri)
          .timeout(const Duration(seconds: 3));
      final response = await request.close().timeout(
        const Duration(seconds: 3),
      );
      await response.drain<void>();
      return response.statusCode == 200;
    } catch (_) {
      return false;
    } finally {
      client.close(force: true);
    }
  }
}

/// Caches probe metadata + latest status in Drift and exposes it as a stream.
class ProbeRepository {
  ProbeRepository(this._db, this._source);

  final AppDatabase _db;
  final ProbeSource _source;

  Future<bool> checkApiHealth() => _source.checkApiHealth();

  /// Fetch from the source and upsert into the local cache.
  Future<void> refreshFromSource() async {
    final probes = await _source.fetchProbes();
    final now = DateTime.now();
    for (final probe in probes) {
      await _db
          .into(_db.probes)
          .insertOnConflictUpdate(
            ProbesCompanion.insert(
              id: probe.id,
              code: probe.code,
              name: probe.name,
              location: probe.location,
              linkLabel: 'Connected',
              mapX: probe.mapX,
              mapY: probe.mapY,
              updatedAt: now,
            ),
          );
    }
  }

  Stream<List<Probe>> watchProbes() {
    final query = _db.select(_db.probes)
      ..orderBy([(t) => OrderingTerm.asc(t.code)]);
    return query.watch().map(
      (rows) => rows
          .map(
            (row) => Probe(
              id: row.id,
              code: row.code,
              name: row.name,
              location: row.location,
              mapX: row.mapX,
              mapY: row.mapY,
              isDemo: true,
            ),
          )
          .toList(),
    );
  }
}

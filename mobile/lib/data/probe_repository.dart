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

  /// Probes per mine (ids are `<mineId>-p0<n>`), in route order.
  static const probesByMine = <String, List<Probe>>{
    'm07': [
      Probe(
        id: 'm07-p01',
        code: 'P-01',
        name: 'North Face',
        location: 'North access spur',
        mapX: 48,
        mapY: 548,
      ),
      Probe(
        id: 'm07-p02',
        code: 'P-02',
        name: 'East Wall',
        location: 'East gallery approach',
        mapX: 208,
        mapY: 252,
      ),
      Probe(
        id: 'm07-p03',
        code: 'P-03',
        name: 'Lower Drift',
        location: 'Lower drift spur',
        mapX: 320,
        mapY: 72,
      ),
    ],
    'm04': [
      Probe(
        id: 'm04-p01',
        code: 'P-01',
        name: 'Portal Face',
        location: 'Portal access',
        mapX: 58,
        mapY: 532,
      ),
      Probe(
        id: 'm04-p02',
        code: 'P-02',
        name: 'Haulage Wall',
        location: 'East haulage',
        mapX: 190,
        mapY: 300,
      ),
      Probe(
        id: 'm04-p03',
        code: 'P-03',
        name: 'Vent Rise',
        location: 'Return airway',
        mapX: 305,
        mapY: 95,
      ),
    ],
    'm11': [
      Probe(
        id: 'm11-p01',
        code: 'P-01',
        name: 'Deep Face',
        location: 'Main winze',
        mapX: 42,
        mapY: 560,
      ),
      Probe(
        id: 'm11-p02',
        code: 'P-02',
        name: 'Sump Wall',
        location: 'Sump drift',
        mapX: 198,
        mapY: 235,
      ),
      Probe(
        id: 'm11-p03',
        code: 'P-03',
        name: 'Bottom Level',
        location: 'Deep exploration',
        mapX: 312,
        mapY: 60,
      ),
    ],
    'm02': [
      Probe(
        id: 'm02-p01',
        code: 'P-01',
        name: 'West Face',
        location: 'West access',
        mapX: 62,
        mapY: 525,
      ),
      Probe(
        id: 'm02-p02',
        code: 'P-02',
        name: 'Ore Pass',
        location: 'Ore pass 2',
        mapX: 215,
        mapY: 270,
      ),
      Probe(
        id: 'm02-p03',
        code: 'P-03',
        name: 'Top Level',
        location: 'Top exploration',
        mapX: 315,
        mapY: 88,
      ),
    ],
    'm09': [
      Probe(
        id: 'm09-p01',
        code: 'P-01',
        name: 'Stope Crown',
        location: 'Upper stope',
        mapX: 44,
        mapY: 555,
      ),
      Probe(
        id: 'm09-p02',
        code: 'P-02',
        name: 'Stope Wall',
        location: 'Working stope',
        mapX: 202,
        mapY: 242,
      ),
      Probe(
        id: 'm09-p03',
        code: 'P-03',
        name: 'Crown Pillar',
        location: 'Crown access',
        mapX: 326,
        mapY: 66,
      ),
    ],
    'm05': [
      Probe(
        id: 'm05-p01',
        code: 'P-01',
        name: 'Deep Face',
        location: 'Main shaft',
        mapX: 52,
        mapY: 542,
      ),
      Probe(
        id: 'm05-p02',
        code: 'P-02',
        name: 'Pump Wall',
        location: 'Pump chamber',
        mapX: 200,
        mapY: 262,
      ),
      Probe(
        id: 'm05-p03',
        code: 'P-03',
        name: 'Bottom Sump',
        location: 'Bottom level',
        mapX: 318,
        mapY: 78,
      ),
    ],
  };

  /// Mine 07 probes (default mine, kept for existing callers/tests).
  static List<Probe> get demoProbes => probesByMine['m07']!;

  static List<Probe> get allProbes =>
      probesByMine.values.expand((probes) => probes).toList();

  @override
  Future<List<Probe>> fetchProbes() async => allProbes;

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

  /// Probes for one mine, ordered by code (P-01, P-02, P-03).
  Stream<List<Probe>> watchProbesForMine(String mineId) {
    final query = _db.select(_db.probes)
      ..orderBy([(t) => OrderingTerm.asc(t.code)]);
    return query.watch().map(
      (rows) => rows
          .where((row) => row.id.startsWith('$mineId-'))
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

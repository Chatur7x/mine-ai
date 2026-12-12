import 'package:flutter_test/flutter_test.dart';
import 'package:stratawatch/data/mines.dart';
import 'package:stratawatch/data/models.dart';
import 'package:stratawatch/data/probe_repository.dart';

void main() {
  test(
    'demo source returns the three Figma probes, all labelled demo',
    () async {
      const source = DemoProbeSource('');
      final probes = DemoProbeSource.demoProbes;

      expect(probes.map((p) => p.code), ['P-01', 'P-02', 'P-03']);
      expect(probes.map((p) => p.name), [
        'North Face',
        'East Wall',
        'Lower Drift',
      ]);
      expect(probes.every((p) => p.isDemo), isTrue);
      for (final probe in probes) {
        expect(probe.mapX, inInclusiveRange(0, 360));
        expect(probe.mapY, inInclusiveRange(0, 640));
      }
      // fetchProbes covers every mine for the Drift cache seed.
      expect(await source.fetchProbes(), hasLength(18));
    },
  );

  test('six mines each have three uniquely-id probes in range', () {
    expect(demoMines, hasLength(6));
    expect(demoMines.map((m) => m.id).toSet(), hasLength(6));
    expect(
      DemoProbeSource.probesByMine.keys.toSet(),
      demoMines.map((m) => m.id).toSet(),
    );
    final ids = <String>{};
    for (final mine in demoMines) {
      final probes = DemoProbeSource.probesByMine[mine.id]!;
      expect(probes, hasLength(3), reason: mine.id);
      expect(probes.map((p) => p.code), ['P-01', 'P-02', 'P-03']);
      for (final probe in probes) {
        expect(probe.id.startsWith('${mine.id}-'), isTrue);
        expect(ids.add(probe.id), isTrue, reason: 'duplicate ${probe.id}');
        expect(probe.mapX, inInclusiveRange(0, 360));
        expect(probe.mapY, inInclusiveRange(0, 640));
      }
      expect(mineById(mine.id), same(mine));
    }
  });

  test('health check is false without a configured API base URL', () async {
    const source = DemoProbeSource('');
    expect(await source.checkApiHealth(), isFalse);
  });

  test('Probe display name matches Figma row format', () {
    const probe = Probe(
      id: 'p02',
      code: 'P-02',
      name: 'East Wall',
      location: 'East gallery approach',
      mapX: 200,
      mapY: 120,
    );
    expect(probe.displayName, '2 · East Wall');
    expect(probe.number, 2);
  });
}

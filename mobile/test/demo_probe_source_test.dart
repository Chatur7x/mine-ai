import 'package:flutter_test/flutter_test.dart';
import 'package:stratawatch/data/models.dart';
import 'package:stratawatch/data/probe_repository.dart';

void main() {
  test(
    'demo source returns the three Figma probes, all labelled demo',
    () async {
      const source = DemoProbeSource('');
      final probes = await source.fetchProbes();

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
    },
  );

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

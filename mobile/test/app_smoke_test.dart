import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:stratawatch/data/live_repository.dart';
import 'package:stratawatch/data/probe_repository.dart';
import 'package:stratawatch/main.dart';
import 'package:stratawatch/state/providers.dart';
import 'package:stratawatch/theme.dart';
import 'package:stratawatch/widgets/status_alert.dart';
import 'package:stratawatch/widgets/tunnel_map.dart';
import 'package:stratawatch/widgets/waveform_chart.dart';

void main() {
  setUp(() {
    // Native ringtone channel: no-op in tests so alerts show instantly.
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
        .setMockMethodCallHandler(
          const MethodChannel('urfs/alert'),
          (call) async => null,
        );
  });

  tearDown(() {
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
        .setMockMethodCallHandler(const MethodChannel('urfs/alert'), null);
  });

  testWidgets('shows map first, then devices list on tab tap', (tester) async {
    await tester.pumpWidget(
      ProviderScope(
        overrides: [
          probesProvider.overrideWith(
            (ref) => Stream.value(DemoProbeSource.demoProbes),
          ),
        ],
        child: const UrfsApp(),
      ),
    );
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 500));

    expect(find.text('URFS Monitoring'), findsOneWidget);
    expect(find.text('SYNTHETIC DEMO ONLY'), findsNothing);

    await tester.tap(find.text('DEVICES'));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 500));

    expect(find.text('Mine 07'), findsWidgets);
    expect(find.text('1 · North Face'), findsWidgets);
    expect(find.text('3 · Lower Drift'), findsWidgets);

    // LIVE tab is gone: Advanced opens from the top-right menu.
    await tester.tap(find.byIcon(Icons.more_vert));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 300));
    await tester.tap(find.text('Advanced'));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 500));

    expect(find.text('Advanced'), findsWidgets);
    expect(find.text('Show demo alert'), findsOneWidget);
    expect(find.text('Laptop API address'), findsNothing);

    await tester.tap(find.text('Show demo alert'));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 600));
    await tester.pump(const Duration(milliseconds: 600));
    expect(find.text('Warning'), findsOneWidget);

    await tester.tap(find.text('Dismiss'));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 300));
    expect(find.text('Warning'), findsNothing);
  });

  testWidgets('waveform chart renders legend and empty state', (tester) async {
    await tester.pumpWidget(
      MaterialApp(
        theme: strataLightTheme(),
        home: const Scaffold(
          body: WaveformChart(
            reading: LiveReading(
              status: 'NORMAL',
              score: 0.1,
              threshold: 0.9,
              waveformAx: [0, 1, -1, 0.5],
              waveformAy: [0.2, 0.2, 0.2, 0.2],
              waveformAz: [-0.5, 0.5, -0.5, 0.5],
            ),
          ),
        ),
      ),
    );
    await tester.pump();
    expect(find.text('ax'), findsOneWidget);
    expect(find.text('ay'), findsOneWidget);
    expect(find.text('az'), findsOneWidget);
    expect(find.text('No live prediction yet'), findsNothing);

    await tester.pumpWidget(
      MaterialApp(
        theme: strataLightTheme(),
        home: const Scaffold(body: WaveformChart(reading: null)),
      ),
    );
    await tester.pump();
    expect(find.text('No live prediction yet'), findsOneWidget);
  });

  testWidgets('mine plan map renders and fits', (tester) async {
    await tester.pumpWidget(
      MaterialApp(
        theme: strataLightTheme(),
        home: Scaffold(
          body: InteractiveTunnelMap(
            probes: DemoProbeSource.demoProbes,
            selectedId: 'p02',
            kind: MapKind.minePlan,
            onProbeTap: (_) {},
          ),
        ),
      ),
    );
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 600));
    expect(find.byType(InteractiveTunnelMap), findsOneWidget);
  });

  testWidgets('status alert dialog shows warning and dismiss', (tester) async {
    await tester.pumpWidget(
      MaterialApp(
        theme: strataLightTheme(),
        home: Scaffold(
          body: StatusAlertDialog(
            alert: LiveAlert(
              health: LiveHealth.warning,
              statusCode: 2,
              occurredAt: DateTime(2026, 12, 12),
            ),
          ),
        ),
      ),
    );
    await tester.pump();
    expect(find.text('Warning'), findsOneWidget);
    expect(find.textContaining('status 2'), findsOneWidget);
    expect(find.text('Dismiss'), findsOneWidget);
  });
}

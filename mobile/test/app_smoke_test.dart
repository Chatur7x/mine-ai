import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:stratawatch/data/probe_repository.dart';
import 'package:stratawatch/main.dart';
import 'package:stratawatch/state/providers.dart';

void main() {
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
    expect(find.text('SYNTHETIC DEMO ONLY'), findsWidgets);

    await tester.tap(find.text('DEVICES'));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 500));

    expect(find.text('Devices'), findsOneWidget);
    expect(find.text('1 · North Face'), findsWidgets);
    expect(find.text('3 · Lower Drift'), findsWidgets);

    await tester.tap(find.text('LIVE'));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 500));

    expect(find.text('Live demo'), findsOneWidget);
    expect(find.text('Laptop API address'), findsOneWidget);
  });
}

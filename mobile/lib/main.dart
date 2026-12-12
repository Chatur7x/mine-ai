import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'data/live_repository.dart';
import 'features/nodes_screen.dart';
import 'features/route_screen.dart';
import 'state/providers.dart';
import 'theme.dart';
import 'widgets/status_alert.dart';

void main() {
  runApp(const ProviderScope(child: UrfsApp()));
}

class UrfsApp extends ConsumerWidget {
  const UrfsApp({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return MaterialApp(
      title: 'URFS Monitoring',
      debugShowCheckedModeBanner: false,
      theme: strataLightTheme(),
      darkTheme: strataDarkTheme(),
      themeMode: ref.watch(themeModeProvider),
      home: const AppShell(),
    );
  }
}

/// Floating bottom navigation (Map / Devices). The live stream and
/// theme are under Advanced, opened from the top-right menu.
/// IndexedStack keeps each screen — including the map camera —
/// alive while switching tabs.
class AppShell extends ConsumerStatefulWidget {
  const AppShell({super.key});

  @override
  ConsumerState<AppShell> createState() => _AppShellState();
}

class _AppShellState extends ConsumerState<AppShell>
    with WidgetsBindingObserver {
  static const _destinations = ['MAP', 'DEVICES'];

  late final LiveNotifier _liveNotifier;

  @override
  void initState() {
    super.initState();
    _liveNotifier = ref.read(liveProvider.notifier);
    WidgetsBinding.instance.addObserver(this);
    // App-level live polling: node status/graph need data on every tab,
    // not just LIVE. Paused automatically when the app is backgrounded.
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted) _liveNotifier.setActive(true);
    });
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.resumed) {
      _liveNotifier.setActive(true);
    } else if (state == AppLifecycleState.paused ||
        state == AppLifecycleState.hidden) {
      _liveNotifier.setActive(false);
    }
  }

  @override
  void dispose() {
    _liveNotifier.setActive(false);
    WidgetsBinding.instance.removeObserver(this);
    super.dispose();
  }

  bool _alertOpen = false;

  Future<void> _showAlert(LiveAlert alert) async {
    if (_alertOpen) return;
    _alertOpen = true;
    await playAlertSound();
    if (mounted) {
      await showDialog<void>(
        context: context,
        barrierDismissible: false,
        builder: (_) => StatusAlertDialog(alert: alert),
      );
    }
    await stopAlertSound();
    _alertOpen = false;
    if (mounted) _liveNotifier.ackAlert();
  }

  @override
  Widget build(BuildContext context) {
    ref.listen<LiveState>(liveProvider, (previous, next) {
      final alert = next.alert;
      if (alert != null && alert != previous?.alert) {
        unawaited(_showAlert(alert));
      }
    });
    final p = Theme.of(context).strata;
    final index = ref.watch(navigationIndexProvider);

    return Scaffold(
      body: SafeArea(
        bottom: false,
        child: IndexedStack(
          index: index,
          children: const [RouteScreen(), NodesScreen()],
        ),
      ),
      bottomNavigationBar: Container(
        color: Colors.transparent,
        padding: const EdgeInsets.fromLTRB(16, 8, 16, 16),
        child: Container(
          decoration: BoxDecoration(
            color: p.surface,
            borderRadius: BorderRadius.circular(24),
            border: Border.all(color: p.border),
            boxShadow: [
              BoxShadow(
                color: p.ink.withValues(alpha: 0.06),
                blurRadius: 18,
                offset: const Offset(0, 6),
              ),
            ],
          ),
          child: Row(
            children: [
              for (var i = 0; i < _destinations.length; i++)
                Expanded(
                  child: Semantics(
                    label: _destinations[i].toLowerCase(),
                    selected: i == index,
                    button: true,
                    child: InkWell(
                      borderRadius: BorderRadius.circular(18),
                      onTap: () =>
                          ref.read(navigationIndexProvider.notifier).state = i,
                      child: Container(
                        margin: const EdgeInsets.all(6),
                        padding: const EdgeInsets.symmetric(vertical: 10),
                        decoration: BoxDecoration(
                          color: i == index ? p.surfaceAlt : Colors.transparent,
                          borderRadius: BorderRadius.circular(18),
                        ),
                        child: Column(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            Text(
                              _destinations[i],
                              style: TextStyle(
                                color: i == index ? p.accent : p.muted,
                                fontSize: 11,
                                fontWeight: FontWeight.w800,
                                letterSpacing: 1.0,
                              ),
                            ),
                            const SizedBox(height: 5),
                            Container(
                              width: 5,
                              height: 5,
                              decoration: BoxDecoration(
                                color: i == index ? p.gold : p.border,
                                shape: BoxShape.circle,
                              ),
                            ),
                          ],
                        ),
                      ),
                    ),
                  ),
                ),
            ],
          ),
        ),
      ),
    );
  }
}

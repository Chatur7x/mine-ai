import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../data/database.dart';
import '../data/live_repository.dart';
import '../data/models.dart';
import '../data/probe_repository.dart';

final databaseProvider = Provider<AppDatabase>((ref) {
  final db = AppDatabase(appDatabaseExecutor());
  ref.onDispose(db.close);
  return db;
});

final probeSourceProvider = Provider<ProbeSource>(
  (ref) => const DemoProbeSource(apiBaseUrl),
);

final probeRepositoryProvider = Provider<ProbeRepository>(
  (ref) => ProbeRepository(
    ref.watch(databaseProvider),
    ref.watch(probeSourceProvider),
  ),
);

/// Probes from the local Drift cache, seeded from the source on first watch.
final probesProvider = StreamProvider<List<Probe>>((ref) async* {
  final repo = ref.watch(probeRepositoryProvider);
  await repo.refreshFromSource();
  yield* repo.watchProbes();
});

final selectedProbeIdProvider = StateProvider<String>((ref) => 'p02');

final selectedProbeProvider = Provider<Probe?>((ref) {
  final probes = ref.watch(probesProvider).valueOrNull;
  if (probes == null || probes.isEmpty) return null;
  final id = ref.watch(selectedProbeIdProvider);
  for (final probe in probes) {
    if (probe.id == id) return probe;
  }
  return probes.first;
});

final themeModeProvider = StateProvider<ThemeMode>((ref) => ThemeMode.light);

final navigationIndexProvider = StateProvider<int>((ref) => 0);

final liveSourceProvider = Provider<LiveSource>((ref) => HttpLiveSource());

class LiveState {
  const LiveState({required this.endpoint, this.reading, this.error});

  final String endpoint;
  final LiveReading? reading;
  final String? error;

  LiveState copyWith({String? endpoint, LiveReading? reading, String? error}) {
    return LiveState(
      endpoint: endpoint ?? this.endpoint,
      reading: reading ?? this.reading,
      error: error,
    );
  }
}

/// Polls the live-demo endpoint while the app is foregrounded
/// (started/stopped by AppShell lifecycle), so map/detail status
/// pills and graphs stay current on every tab.
class LiveNotifier extends StateNotifier<LiveState> {
  LiveNotifier(this._source, String initialEndpoint)
    : super(LiveState(endpoint: initialEndpoint));

  final LiveSource _source;
  Timer? _timer;
  bool _active = false;
  bool _inFlight = false;

  static const _interval = Duration(seconds: 2);

  void _startTimer() {
    _timer?.cancel();
    if (state.endpoint.isEmpty) return;
    _timer = Timer.periodic(_interval, (_) => unawaited(pollNow()));
  }

  void setActive(bool active) {
    if (!active) {
      _active = false;
      _timer?.cancel();
      _timer = null;
      return;
    }
    if (_active) return;
    _active = true;
    unawaited(pollNow());
    _startTimer();
  }

  void setEndpoint(String raw) {
    final endpoint = raw.trim().replaceAll(RegExp(r'/+$'), '');
    state = state.copyWith(
      endpoint: endpoint,
      error: endpoint.isEmpty ? 'Enter the laptop API address.' : null,
    );
    if (endpoint.isNotEmpty && _active) {
      _startTimer();
      unawaited(pollNow());
    }
  }

  Future<void> pollNow() async {
    if (_inFlight || !_active) return;
    if (state.endpoint.isEmpty) {
      state = state.copyWith(error: 'Enter the laptop API address.');
      return;
    }
    _inFlight = true;
    try {
      final reading = await _source.fetchLatest(state.endpoint);
      if (mounted) state = state.copyWith(reading: reading, error: null);
    } on FormatException catch (e) {
      if (mounted) state = state.copyWith(error: e.message);
    } on LiveApiException catch (e) {
      if (mounted) state = state.copyWith(error: e.message);
    } catch (_) {
      if (mounted) {
        state = state.copyWith(error: 'Could not reach the laptop API.');
      }
    } finally {
      _inFlight = false;
    }
  }

  @override
  void dispose() {
    _timer?.cancel();
    super.dispose();
  }
}

final liveProvider = StateNotifierProvider<LiveNotifier, LiveState>(
  (ref) => LiveNotifier(ref.watch(liveSourceProvider), apiBaseUrl),
);

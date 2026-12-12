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

final selectedMineProvider = StateProvider<String>((ref) => 'm07');

/// Probes for the selected mine, from the local Drift cache, seeded
/// from the source on first watch.
final probesProvider = StreamProvider<List<Probe>>((ref) async* {
  final repo = ref.watch(probeRepositoryProvider);
  final mineId = ref.watch(selectedMineProvider);
  await repo.refreshFromSource();
  yield* repo.watchProbesForMine(mineId);
});

final selectedProbeIdProvider = StateProvider<String>((ref) => 'm07-p02');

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
  const LiveState({
    required this.endpoint,
    this.reading,
    this.error,
    this.alert,
  });

  final String endpoint;
  final LiveReading? reading;
  final String? error;

  /// Set when health transitions into WARNING/CRITICAL; cleared on ack.
  final LiveAlert? alert;

  LiveState copyWith({
    String? endpoint,
    LiveReading? reading,
    String? error,
    LiveAlert? alert,
    bool clearAlert = false,
  }) {
    return LiveState(
      endpoint: endpoint ?? this.endpoint,
      reading: reading ?? this.reading,
      error: error,
      alert: clearAlert ? null : (alert ?? this.alert),
    );
  }
}

/// Polls the live-demo endpoint while the app is foregrounded
/// (started/stopped by AppShell lifecycle), so map/detail status
/// pills and graphs stay current on every tab.
class LiveNotifier extends StateNotifier<LiveState> {
  LiveNotifier(this._source, this._supabaseSource, String initialEndpoint)
    : super(LiveState(endpoint: initialEndpoint));

  final LiveSource _source;
  final LiveSource? _supabaseSource;
  Timer? _timer;
  bool _active = false;
  bool _inFlight = false;

  static const _interval = Duration(seconds: 2);

  void _startTimer() {
    _timer?.cancel();
    if (state.endpoint.isEmpty && _supabaseSource == null) return;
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
      error: endpoint.isEmpty && _supabaseSource == null
          ? 'No live data source configured.'
          : null,
    );
    if (_active && (endpoint.isNotEmpty || _supabaseSource != null)) {
      _startTimer();
      unawaited(pollNow());
    }
  }

  void ackAlert() {
    if (state.alert != null) state = state.copyWith(clearAlert: true);
  }

  /// Fire a demo Warning alert immediately (Advanced tab button).
  /// Only drives the alert UI/sound; it does not fake a reading.
  void showDemoAlert() {
    state = state.copyWith(
      alert: LiveAlert(
        health: LiveHealth.warning,
        statusCode: 2,
        occurredAt: DateTime.now(),
      ),
    );
  }

  String _errorMessage(Object error) {
    if (error is FormatException) return error.message;
    if (error is LiveApiException) return error.message;
    return _supabaseSource != null
        ? 'Could not reach live data sources.'
        : 'Could not reach the live API.';
  }

  Future<void> pollNow() async {
    if (_inFlight || !_active) return;
    if (state.endpoint.isEmpty && _supabaseSource == null) {
      state = state.copyWith(error: 'No live data source configured.');
      return;
    }
    _inFlight = true;
    try {
      LiveReading? backend;
      LiveReading? supabase;
      Object? firstError;
      if (state.endpoint.isNotEmpty) {
        try {
          backend = await _source.fetchLatest(state.endpoint);
        } catch (e) {
          firstError ??= e;
        }
      }
      if (_supabaseSource != null) {
        try {
          supabase = await _supabaseSource.fetchLatest(state.endpoint);
        } catch (e) {
          firstError ??= e;
        }
      }
      if (backend == null && supabase == null) {
        if (mounted) {
          state = state.copyWith(
            error: firstError == null
                ? 'Could not reach the live API.'
                : _errorMessage(firstError),
          );
        }
        return;
      }
      final merged = mergeReadings(backend, supabase);
      final previousHealth = healthForReading(state.reading);
      final newHealth = healthForReading(merged);
      var alert = state.alert;
      if ((newHealth == LiveHealth.warning ||
              newHealth == LiveHealth.critical) &&
          newHealth != previousHealth) {
        alert = LiveAlert(
          health: newHealth,
          statusCode: merged.statusCode,
          occurredAt: DateTime.now(),
        );
      }
      if (mounted) {
        state = state.copyWith(reading: merged, error: null, alert: alert);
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

const _supabaseUrl = String.fromEnvironment('SUPABASE_URL');
const _supabaseAnonKey = String.fromEnvironment('SUPABASE_ANON_KEY');

final liveProvider = StateNotifierProvider<LiveNotifier, LiveState>(
  (ref) => LiveNotifier(
    ref.watch(liveSourceProvider),
    (_supabaseUrl.isNotEmpty && _supabaseAnonKey.isNotEmpty)
        ? SupabaseLiveSource(_supabaseUrl, _supabaseAnonKey)
        : null,
    apiBaseUrl,
  ),
);

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../data/database.dart';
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

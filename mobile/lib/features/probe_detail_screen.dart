import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../state/providers.dart';
import '../theme.dart';
import '../widgets/probe_widgets.dart';
import '../widgets/strata_widgets.dart';
import '../widgets/tunnel_map.dart';
import '../widgets/waveform_chart.dart';

/// Full-screen device view, reached by tapping the focused marker/card
/// again on the map. The bottom card shows the shared live stream's
/// health (OK / WARNING / CRITICAL) and ax/ay/az waveform when the
/// backend is serving readings.
class ProbeDetailScreen extends ConsumerWidget {
  const ProbeDetailScreen({super.key, required this.probeId});

  final String probeId;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final p = Theme.of(context).strata;
    final probesAsync = ref.watch(probesProvider);
    final probes = probesAsync.valueOrNull;
    final probe = (probes == null || probes.isEmpty)
        ? null
        : probes.firstWhere((e) => e.id == probeId, orElse: () => probes.first);
    final reading = ref.watch(liveProvider).reading;

    return Scaffold(
      backgroundColor: p.background,
      // SizedBox.expand: Scaffold gives loose body constraints, and a
      // default Stack would shrink-wrap to the top bar instead of
      // filling the screen.
      body: SizedBox.expand(
        child: Stack(
          children: [
            if (probes != null && probe != null)
              Positioned.fill(
                child: Material(
                  color: Colors.transparent,
                  child: InteractiveTunnelMap(
                    probes: probes,
                    selectedId: probe.id,
                    focusProbe: probe,
                    showCompass: false,
                    controlsBottomInset: 284,
                    onProbeTap: (tapped) {
                      ref.read(selectedProbeIdProvider.notifier).state =
                          tapped.id;
                      if (tapped.id != probe.id) {
                        Navigator.of(context).pushReplacement(
                          MaterialPageRoute<void>(
                            builder: (_) =>
                                ProbeDetailScreen(probeId: tapped.id),
                          ),
                        );
                      }
                    },
                  ),
                ),
              ),
            SafeArea(
              bottom: false,
              child: Row(
                children: [
                  IconButton(
                    tooltip: 'Back',
                    icon: Icon(Icons.arrow_back, color: p.ink),
                    onPressed: () => Navigator.of(context).maybePop(),
                  ),
                  Expanded(
                    child: Text(
                      probe?.displayName ?? 'Device',
                      style: TextStyle(
                        color: p.ink,
                        fontSize: 17,
                        fontWeight: FontWeight.w800,
                      ),
                    ),
                  ),
                  const SizedBox(width: 12),
                ],
              ),
            ),
            if (probesAsync.isLoading && probes == null)
              const Center(child: CircularProgressIndicator()),
            if (probe != null)
              Positioned(
                left: 16,
                right: 16,
                bottom: 16,
                child: StrataCard(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Row(
                        children: [
                          DeviceDisc(probe: probe, size: 40),
                          const SizedBox(width: 14),
                          Expanded(
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Text(
                                  probe.location,
                                  style: TextStyle(
                                    color: p.muted,
                                    fontSize: 12,
                                  ),
                                ),
                                const SizedBox(height: 6),
                                Row(
                                  children: [
                                    Container(
                                      width: 7,
                                      height: 7,
                                      decoration: BoxDecoration(
                                        color: p.success,
                                        shape: BoxShape.circle,
                                      ),
                                    ),
                                    const SizedBox(width: 6),
                                    Text(
                                      'Connected',
                                      style: TextStyle(
                                        color: p.success,
                                        fontSize: 12,
                                        fontWeight: FontWeight.w600,
                                      ),
                                    ),
                                  ],
                                ),
                              ],
                            ),
                          ),
                        ],
                      ),
                      const SizedBox(height: 12),
                      Divider(height: 1, color: p.border),
                      const SizedBox(height: 12),
                      Row(
                        children: [
                          Text(
                            'LIVE STREAM',
                            style: TextStyle(
                              color: p.muted,
                              fontSize: 10,
                              fontWeight: FontWeight.w800,
                              letterSpacing: 1.1,
                            ),
                          ),
                          const Spacer(),
                          const LiveStatusPill(),
                        ],
                      ),
                      const SizedBox(height: 10),
                      WaveformChart(reading: reading, height: 104),
                    ],
                  ),
                ),
              ),
            if (probes != null && probe == null)
              Center(
                child: Text(
                  'Device not found.',
                  style: TextStyle(color: p.muted, fontSize: 13),
                ),
              ),
          ],
        ),
      ),
    );
  }
}

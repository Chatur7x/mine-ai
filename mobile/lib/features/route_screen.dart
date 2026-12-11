import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../data/models.dart';
import '../state/providers.dart';
import '../theme.dart';
import '../widgets/probe_widgets.dart';
import '../widgets/strata_widgets.dart';
import '../widgets/tunnel_map.dart';

/// Main screen: full-screen tunnel map.
///
/// Tap a marker → animated zoom to that device + compact detail overlay.
/// Tap the focused marker (or the compact card) again → full-page detail.
/// FIT (in the map controls) returns to the whole route.
class RouteScreen extends ConsumerStatefulWidget {
  const RouteScreen({super.key});

  @override
  ConsumerState<RouteScreen> createState() => _RouteScreenState();
}

class _RouteScreenState extends ConsumerState<RouteScreen> {
  final GlobalKey<InteractiveTunnelMapState> _mapKey =
      GlobalKey<InteractiveTunnelMapState>();

  /// Stage state: null = whole-route stage, otherwise the zoomed device id.
  String? _focusedId;

  TunnelMapStyle _style = TunnelMapStyle.standard;

  void _cycleStyle() {
    setState(
      () => _style = TunnelMapStyle
          .values[(_style.index + 1) % TunnelMapStyle.values.length],
    );
  }

  void _onProbeTap(Probe probe) {
    ref.read(selectedProbeIdProvider.notifier).state = probe.id;
    if (_focusedId != probe.id) {
      setState(() => _focusedId = probe.id);
      _mapKey.currentState?.zoomToProbe(probe, factor: 1.9);
    } else {
      _mapKey.currentState?.zoomToProbe(probe, factor: 2.8);
      openProbeDetail(context, probe);
    }
  }

  @override
  Widget build(BuildContext context) {
    final p = Theme.of(context).strata;
    final probesAsync = ref.watch(probesProvider);
    final selected = ref.watch(selectedProbeProvider);
    final showCompact =
        selected != null && _focusedId != null && selected.id == _focusedId;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(16, 10, 8, 10),
          child: Row(
            children: [
              Expanded(
                child: Text(
                  'URFS Monitoring',
                  style: TextStyle(
                    color: p.ink,
                    fontSize: 17,
                    fontWeight: FontWeight.w800,
                  ),
                ),
              ),
              const DemoChip(),
              const ThemeToggle(),
            ],
          ),
        ),
        Expanded(
          child: probesAsync.when(
            loading: () => const Center(child: CircularProgressIndicator()),
            error: (error, _) => Center(
              child: Text(
                "Couldn't load devices.",
                style: TextStyle(color: p.muted, fontSize: 13),
              ),
            ),
            data: (probes) => Stack(
              children: [
                Positioned.fill(
                  child: InteractiveTunnelMap(
                    key: _mapKey,
                    probes: probes,
                    selectedId: selected?.id,
                    style: _style,
                    onProbeTap: _onProbeTap,
                    onFit: () {
                      if (_focusedId != null) {
                        setState(() => _focusedId = null);
                      }
                    },
                  ),
                ),
                Positioned(
                  left: 12,
                  top: 12,
                  child: Container(
                    padding: const EdgeInsets.symmetric(
                      horizontal: 10,
                      vertical: 7,
                    ),
                    decoration: BoxDecoration(
                      color: p.surface,
                      borderRadius: BorderRadius.circular(999),
                      border: Border.all(color: p.border),
                    ),
                    child: Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        _LegendLine(color: p.accent, label: 'PRIMARY'),
                        const SizedBox(width: 12),
                        _LegendLine(color: p.gold, label: 'ACCESS'),
                        const SizedBox(width: 10),
                        Container(width: 1, height: 14, color: p.border),
                        Tooltip(
                          message: 'Map style: ${_style.name}',
                          child: InkWell(
                            onTap: _cycleStyle,
                            child: Padding(
                              padding: const EdgeInsets.symmetric(
                                horizontal: 6,
                              ),
                              child: Icon(
                                Icons.tune,
                                size: 16,
                                color: _style == TunnelMapStyle.standard
                                    ? p.muted
                                    : p.accent,
                              ),
                            ),
                          ),
                        ),
                      ],
                    ),
                  ),
                ),
                Positioned(
                  left: 16,
                  right: 16,
                  bottom: 16,
                  child: AnimatedSwitcher(
                    duration: const Duration(milliseconds: 260),
                    transitionBuilder: (child, animation) => FadeTransition(
                      opacity: animation,
                      child: SlideTransition(
                        position: Tween<Offset>(
                          begin: const Offset(0, 0.08),
                          end: Offset.zero,
                        ).animate(animation),
                        child: child,
                      ),
                    ),
                    child: !showCompact
                        ? const SizedBox.shrink(key: ValueKey('compact-none'))
                        : Material(
                            key: ValueKey('compact-${selected.id}'),
                            color: Colors.transparent,
                            child: StrataCard(
                              onTap: () => openProbeDetail(context, selected),
                              child: Row(
                                children: [
                                  DeviceDisc(probe: selected, size: 40),
                                  const SizedBox(width: 14),
                                  Expanded(
                                    child: Column(
                                      crossAxisAlignment:
                                          CrossAxisAlignment.start,
                                      children: [
                                        Text(
                                          selected.displayName,
                                          style: TextStyle(
                                            color: p.ink,
                                            fontSize: 15,
                                            fontWeight: FontWeight.w800,
                                          ),
                                        ),
                                        const SizedBox(height: 3),
                                        Text(
                                          selected.location,
                                          style: TextStyle(
                                            color: p.muted,
                                            fontSize: 12,
                                          ),
                                        ),
                                      ],
                                    ),
                                  ),
                                  Container(
                                    width: 8,
                                    height: 8,
                                    decoration: BoxDecoration(
                                      color: p.success,
                                      shape: BoxShape.circle,
                                    ),
                                  ),
                                  const SizedBox(width: 4),
                                  Icon(Icons.chevron_right, color: p.muted),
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
      ],
    );
  }
}

class _LegendLine extends StatelessWidget {
  const _LegendLine({required this.color, required this.label});

  final Color color;
  final String label;

  @override
  Widget build(BuildContext context) {
    final p = Theme.of(context).strata;
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        Container(
          width: 18,
          height: 3,
          decoration: BoxDecoration(
            color: color,
            borderRadius: BorderRadius.circular(2),
          ),
        ),
        const SizedBox(width: 6),
        Text(
          label,
          style: TextStyle(
            color: p.muted,
            fontSize: 9,
            fontWeight: FontWeight.w700,
            letterSpacing: 1.0,
          ),
        ),
      ],
    );
  }
}

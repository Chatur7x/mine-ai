import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../data/mines.dart';
import '../data/models.dart';
import '../state/providers.dart';
import '../theme.dart';
import '../widgets/probe_widgets.dart';

/// Device list: tap a row → larger box → tap it → full-page detail.
class NodesScreen extends ConsumerStatefulWidget {
  const NodesScreen({super.key});

  @override
  ConsumerState<NodesScreen> createState() => _NodesScreenState();
}

class _NodesScreenState extends ConsumerState<NodesScreen> {
  String? _expandedId;

  void _toggleProbe(Probe probe) {
    ref.read(selectedProbeIdProvider.notifier).state = probe.id;
    setState(() {
      _expandedId = _expandedId == probe.id ? null : probe.id;
    });
  }

  @override
  Widget build(BuildContext context) {
    final p = Theme.of(context).strata;
    final probesAsync = ref.watch(probesProvider);
    final mine = mineById(ref.watch(selectedMineProvider));

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(16, 10, 8, 10),
          child: Row(
            children: [
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      mine.name,
                      style: TextStyle(
                        color: p.ink,
                        fontSize: 17,
                        fontWeight: FontWeight.w800,
                      ),
                    ),
                    Text(
                      '${mine.region} · ${mine.levelLabel}',
                      style: TextStyle(color: p.muted, fontSize: 11),
                    ),
                  ],
                ),
              ),
              const AdvancedMenuButton(),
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
            data: (probes) {
              return ListView(
                padding: const EdgeInsets.fromLTRB(20, 8, 20, 24),
                children: [
                  for (var i = 0; i < probes.length; i++) ...[
                    _StaggerItem(
                      index: i,
                      child: ProbeListRow(
                        probe: probes[i],
                        isExpanded: probes[i].id == _expandedId,
                        onTap: () => _toggleProbe(probes[i]),
                      ),
                    ),
                    // Expanded detail opens directly under its own row.
                    AnimatedSize(
                      duration: const Duration(milliseconds: 280),
                      curve: Curves.easeInOut,
                      alignment: Alignment.topCenter,
                      child: probes[i].id == _expandedId
                          ? Padding(
                              key: ValueKey(probes[i].id),
                              padding: const EdgeInsets.only(top: 12),
                              child: ProbeExpandedCard(probe: probes[i]),
                            )
                          : const SizedBox.shrink(),
                    ),
                    if (i != probes.length - 1) const SizedBox(height: 12),
                  ],
                ],
              );
            },
          ),
        ),
      ],
    );
  }
}

/// Fade + rise entrance, staggered by list index (plays once on mount).
class _StaggerItem extends StatelessWidget {
  const _StaggerItem({required this.index, required this.child});

  final int index;
  final Widget child;

  @override
  Widget build(BuildContext context) {
    return TweenAnimationBuilder<double>(
      tween: Tween(begin: 0, end: 1),
      duration: Duration(milliseconds: 300 + index * 80),
      curve: Curves.easeOut,
      builder: (context, t, child) => Opacity(
        opacity: t,
        child: Transform.translate(
          offset: Offset(0, 10 * (1 - t)),
          child: child,
        ),
      ),
      child: child,
    );
  }
}

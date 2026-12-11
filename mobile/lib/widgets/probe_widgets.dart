import 'package:flutter/material.dart';

import '../data/models.dart';
import '../features/probe_detail_screen.dart';
import '../theme.dart';
import 'strata_widgets.dart';

/// Unique per source screen so tabs kept alive in an IndexedStack never
/// register duplicate hero tags.
String heroTagFor(Probe probe, String source) => 'probe-$source-${probe.id}';

/// Push the full-page device detail (Hero flight from the tapped card).
void openProbeDetail(BuildContext context, Probe probe, {String? heroTag}) {
  Navigator.of(context).push(
    MaterialPageRoute<void>(
      builder: (_) => ProbeDetailScreen(
        probeId: probe.id,
        heroTag: heroTag ?? heroTagFor(probe, 'detail'),
      ),
    ),
  );
}

/// Gold numbered disc, matching the map markers.
class DeviceDisc extends StatelessWidget {
  const DeviceDisc({super.key, required this.probe, this.size = 34});

  final Probe probe;
  final double size;

  @override
  Widget build(BuildContext context) {
    final p = Theme.of(context).strata;
    return Container(
      width: size,
      height: size,
      alignment: Alignment.center,
      decoration: BoxDecoration(
        color: p.gold,
        shape: BoxShape.circle,
        border: Border.all(color: p.ink, width: 1.5),
      ),
      child: Text(
        '${probe.number}',
        style: TextStyle(
          color: p.ink,
          fontSize: size * 0.42,
          fontWeight: FontWeight.w800,
        ),
      ),
    );
  }
}

/// Small device row: number, name, connected dot.
class ProbeListRow extends StatelessWidget {
  const ProbeListRow({
    super.key,
    required this.probe,
    required this.isExpanded,
    required this.onTap,
  });

  final Probe probe;
  final bool isExpanded;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final p = Theme.of(context).strata;
    return Material(
      color: Colors.transparent,
      child: InkWell(
        borderRadius: BorderRadius.circular(20),
        onTap: onTap,
        child: Container(
          height: 60,
          padding: const EdgeInsets.symmetric(horizontal: 14),
          decoration: BoxDecoration(
            color: p.surface,
            borderRadius: BorderRadius.circular(20),
            border: Border.all(color: p.border),
          ),
          child: Row(
            children: [
              DeviceDisc(probe: probe),
              const SizedBox(width: 14),
              Expanded(
                child: Column(
                  mainAxisAlignment: MainAxisAlignment.center,
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      probe.displayName,
                      style: TextStyle(
                        color: p.ink,
                        fontSize: 13,
                        fontWeight: FontWeight.w800,
                      ),
                    ),
                    const SizedBox(height: 3),
                    Text(
                      'Connected',
                      style: TextStyle(color: p.muted, fontSize: 11),
                    ),
                  ],
                ),
              ),
              Icon(
                isExpanded
                    ? Icons.keyboard_arrow_up
                    : Icons.keyboard_arrow_down,
                size: 18,
                color: p.muted,
              ),
              const SizedBox(width: 6),
              Container(
                width: 8,
                height: 8,
                decoration: BoxDecoration(
                  color: p.success,
                  shape: BoxShape.circle,
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

/// Larger device box shown after tapping a row. Tapping it opens the
/// full-page detail (Hero animation).
class ProbeExpandedCard extends StatelessWidget {
  const ProbeExpandedCard({
    super.key,
    required this.probe,
    required this.heroTag,
  });

  final Probe probe;
  final String heroTag;

  @override
  Widget build(BuildContext context) {
    final p = Theme.of(context).strata;
    return Hero(
      tag: heroTag,
      child: Material(
        color: Colors.transparent,
        child: StrataCard(
          onTap: () => openProbeDetail(context, probe, heroTag: heroTag),
          child: Row(
            children: [
              DeviceDisc(probe: probe, size: 40),
              const SizedBox(width: 14),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      probe.displayName,
                      style: TextStyle(
                        color: p.ink,
                        fontSize: 15,
                        fontWeight: FontWeight.w800,
                      ),
                    ),
                    const SizedBox(height: 3),
                    Text(
                      probe.location,
                      style: TextStyle(color: p.muted, fontSize: 12),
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
              Icon(Icons.chevron_right, color: p.muted),
            ],
          ),
        ),
      ),
    );
  }
}

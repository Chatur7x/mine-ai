import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../data/live_repository.dart';
import '../data/models.dart';
import '../features/advanced_screen.dart';
import '../features/probe_detail_screen.dart';
import '../state/providers.dart';
import '../theme.dart';
import 'strata_widgets.dart';

/// Live-stream health pill: OK / WARNING / CRITICAL from the latest
/// reading's score vs threshold, or "No live data" when none is available.
class LiveStatusPill extends ConsumerWidget {
  const LiveStatusPill({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final p = Theme.of(context).strata;
    final health = healthForReading(ref.watch(liveProvider).reading);
    final (color, label) = switch (health) {
      LiveHealth.ok => (p.success, health.label),
      LiveHealth.warning => (p.gold, health.label),
      LiveHealth.critical => (
        Theme.of(context).colorScheme.error,
        health.label,
      ),
      LiveHealth.unknown => (p.muted, health.label),
    };
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
      decoration: BoxDecoration(
        color: p.surfaceAlt,
        borderRadius: BorderRadius.circular(999),
        border: Border.all(color: p.border),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Container(
            width: 7,
            height: 7,
            decoration: BoxDecoration(color: color, shape: BoxShape.circle),
          ),
          const SizedBox(width: 5),
          Text(
            label,
            style: TextStyle(
              color: color,
              fontSize: 10,
              fontWeight: FontWeight.w800,
              letterSpacing: 0.6,
            ),
          ),
        ],
      ),
    );
  }
}

/// Push the full-page device detail.
void openProbeDetail(BuildContext context, Probe probe) {
  Navigator.of(context).push(
    MaterialPageRoute<void>(
      builder: (_) => ProbeDetailScreen(probeId: probe.id),
    ),
  );
}

/// Top-right overflow menu (⋮) opening the Advanced screen.
class AdvancedMenuButton extends StatelessWidget {
  const AdvancedMenuButton({super.key});

  @override
  Widget build(BuildContext context) {
    final p = Theme.of(context).strata;
    return PopupMenuButton<String>(
      icon: Icon(Icons.more_vert, color: p.ink),
      tooltip: 'More',
      onSelected: (_) => Navigator.of(
        context,
      ).push(MaterialPageRoute<void>(builder: (_) => const AdvancedScreen())),
      itemBuilder: (_) => [
        PopupMenuItem<String>(
          value: 'advanced',
          child: Row(
            children: [
              Icon(Icons.tune, size: 18, color: p.accent),
              const SizedBox(width: 10),
              const Text('Advanced'),
            ],
          ),
        ),
      ],
    );
  }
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
          height: 68,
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
              const LiveStatusPill(),
              const SizedBox(width: 6),
              Icon(
                isExpanded
                    ? Icons.keyboard_arrow_up
                    : Icons.keyboard_arrow_down,
                size: 18,
                color: p.muted,
              ),
            ],
          ),
        ),
      ),
    );
  }
}

/// Larger device box shown after tapping a row. Tapping it opens the
/// full-page detail.
class ProbeExpandedCard extends StatelessWidget {
  const ProbeExpandedCard({super.key, required this.probe});

  final Probe probe;

  @override
  Widget build(BuildContext context) {
    final p = Theme.of(context).strata;
    return Material(
      color: Colors.transparent,
      child: StrataCard(
        onTap: () => openProbeDetail(context, probe),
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
                      const LiveStatusPill(),
                      const SizedBox(width: 8),
                      Text(
                        'Connected',
                        style: TextStyle(color: p.muted, fontSize: 12),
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
    );
  }
}

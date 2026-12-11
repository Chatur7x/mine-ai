import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../data/live_repository.dart';
import '../state/providers.dart';
import '../theme.dart';
import '../widgets/strata_widgets.dart';
import '../widgets/waveform_chart.dart';

/// Live-demo tab. Polling is app-level (see AppShell); this tab only
/// sets the endpoint and renders [LiveState].
class LiveScreen extends ConsumerStatefulWidget {
  const LiveScreen({super.key});

  @override
  ConsumerState<LiveScreen> createState() => _LiveScreenState();
}

class _LiveScreenState extends ConsumerState<LiveScreen> {
  late final TextEditingController _endpointController;

  @override
  void initState() {
    super.initState();
    _endpointController = TextEditingController();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted) return;
      _endpointController.text = ref.read(liveProvider).endpoint;
    });
  }

  @override
  void dispose() {
    _endpointController.dispose();
    super.dispose();
  }

  String _fmt(double? value) => value == null ? '—' : value.toStringAsFixed(4);

  String _fmtRaw(double? value) {
    if (value == null) return '—';
    return value == value.roundToDouble()
        ? value.toInt().toString()
        : value.toStringAsFixed(2);
  }

  String _fmtAcceleration(List<double>? values) => values == null
      ? '—'
      : values.map((value) => value.toStringAsFixed(2)).join(', ');

  String _updatedText(LiveReading? reading) {
    final unixS = reading?.updatedAtUnixS;
    if (unixS == null) return 'No live prediction yet';
    final t = DateTime.fromMillisecondsSinceEpoch(unixS * 1000).toLocal();
    final diffS = DateTime.now().difference(t).inSeconds;
    if (diffS < 5) return 'Just now';
    if (diffS < 60) return '$diffS seconds ago';
    if (diffS < 3600) return '${diffS ~/ 60} minutes ago';
    String two(int v) => v.toString().padLeft(2, '0');
    return '${t.year}-${two(t.month)}-${two(t.day)} '
        '${two(t.hour)}:${two(t.minute)}:${two(t.second)}';
  }

  Color _statusColor(BuildContext context, LiveReading? reading) {
    final p = Theme.of(context).strata;
    return switch (reading?.status) {
      'WATCH' => p.gold,
      'NORMAL' => p.success,
      _ => p.accent,
    };
  }

  @override
  Widget build(BuildContext context) {
    final p = Theme.of(context).strata;
    final state = ref.watch(liveProvider);
    final reading = state.reading;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(16, 10, 8, 10),
          child: Row(
            children: [
              Expanded(
                child: Text(
                  'Live demo',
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
          child: ListView(
            padding: const EdgeInsets.fromLTRB(20, 8, 20, 24),
            children: [
              Row(
                children: [
                  Expanded(
                    child: TextField(
                      controller: _endpointController,
                      keyboardType: TextInputType.url,
                      decoration: const InputDecoration(
                        labelText: 'Laptop API address',
                        hintText: 'http://192.168.1.10:8080',
                        border: OutlineInputBorder(),
                        isDense: true,
                      ),
                      onSubmitted: (value) =>
                          ref.read(liveProvider.notifier).setEndpoint(value),
                    ),
                  ),
                  const SizedBox(width: 8),
                  IconButton(
                    tooltip: 'Connect to laptop',
                    icon: const Icon(Icons.refresh),
                    onPressed: () => ref
                        .read(liveProvider.notifier)
                        .setEndpoint(_endpointController.text),
                  ),
                ],
              ),
              const SizedBox(height: 14),
              StrataCard(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        Expanded(
                          child: Text(
                            'LATEST WINDOW',
                            style: TextStyle(
                              color: p.muted,
                              fontSize: 10,
                              fontWeight: FontWeight.w800,
                              letterSpacing: 1,
                            ),
                          ),
                        ),
                        Text(
                          reading?.status ?? 'WAITING',
                          style: TextStyle(
                            color: _statusColor(context, reading),
                            fontWeight: FontWeight.w800,
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 14),
                    Text(
                      _fmt(reading?.score),
                      style: TextStyle(
                        color: p.ink,
                        fontSize: 34,
                        fontWeight: FontWeight.w800,
                      ),
                    ),
                    const SizedBox(height: 4),
                    Text(
                      'Model threshold: ${_fmt(reading?.threshold)}',
                      style: TextStyle(color: p.muted, fontSize: 13),
                    ),
                    const SizedBox(height: 16),
                    Text(
                      'ESP32 linA (firmware units): '
                      '${_fmtAcceleration(reading?.linearAcceleration)}',
                      style: TextStyle(color: p.ink, fontSize: 13),
                    ),
                    Text(
                      'Piezo raw: ${_fmtRaw(reading?.piezoRaw)}',
                      style: TextStyle(color: p.ink, fontSize: 13),
                    ),
                    Text(
                      'ESP32-reported peak frequency (unit unverified): '
                      '${_fmtRaw(reading?.piezoPeakFrequency)}',
                      style: TextStyle(color: p.ink, fontSize: 13),
                    ),
                    Text(
                      'Serial delivery (host estimate): '
                      '${reading?.serialDeliveryRateHz?.toStringAsFixed(1) ?? '—'} rows/s',
                      style: TextStyle(color: p.ink, fontSize: 13),
                    ),
                    Text(
                      'Window buffer: ${reading?.bufferCount ?? 0}/1000',
                      style: TextStyle(color: p.ink, fontSize: 13),
                    ),
                    const SizedBox(height: 10),
                    if (state.error != null)
                      Text(
                        state.error!,
                        style: TextStyle(
                          color: Theme.of(context).colorScheme.error,
                          fontSize: 12,
                        ),
                      )
                    else
                      Text(
                        _updatedText(reading),
                        style: TextStyle(color: p.muted, fontSize: 11),
                      ),
                  ],
                ),
              ),
              const SizedBox(height: 14),
              StrataCard(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      'WAVEFORM',
                      style: TextStyle(
                        color: p.muted,
                        fontSize: 10,
                        fontWeight: FontWeight.w800,
                        letterSpacing: 1,
                      ),
                    ),
                    const SizedBox(height: 10),
                    WaveformChart(reading: reading),
                  ],
                ),
              ),
              const SizedBox(height: 14),
              StrataCard(
                child: Text(
                  'Experimental scores from a synthetic-trained model. '
                  'Not validated for mine safety.',
                  style: TextStyle(color: p.muted, fontSize: 12, height: 1.5),
                ),
              ),
            ],
          ),
        ),
      ],
    );
  }
}

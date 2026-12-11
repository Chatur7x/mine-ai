import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../data/probe_repository.dart';
import '../theme.dart';
import '../widgets/strata_widgets.dart';

class LiveScreen extends ConsumerStatefulWidget {
  const LiveScreen({super.key});

  @override
  ConsumerState<LiveScreen> createState() => _LiveScreenState();
}

class _LiveScreenState extends ConsumerState<LiveScreen> {
  Timer? _timer;
  HttpClient? _client;
  late final TextEditingController _endpointController;
  late String _baseUrl;
  Map<String, dynamic>? _reading;
  String? _error;
  bool _refreshing = false;

  @override
  void initState() {
    super.initState();
    _baseUrl = apiBaseUrl;
    _endpointController = TextEditingController(text: apiBaseUrl);
    _client = HttpClient()..connectionTimeout = const Duration(seconds: 2);
    _refresh();
    _timer = Timer.periodic(const Duration(seconds: 1), (_) => _refresh());
  }

  Future<void> _refresh() async {
    if (_refreshing) return;
    if (_baseUrl.isEmpty) {
      if (mounted) setState(() => _error = 'Enter the laptop API address below.');
      return;
    }
    _refreshing = true;
    try {
      final uri = Uri.parse(_baseUrl).replace(path: '/v1/live/latest');
      final request = await _client!.getUrl(uri).timeout(const Duration(seconds: 3));
      final response = await request.close().timeout(const Duration(seconds: 3));
      final body = await response.transform(utf8.decoder).join();
      if (response.statusCode != 200) throw HttpException('HTTP ${response.statusCode}');
      final data = jsonDecode(body) as Map<String, dynamic>;
      if (mounted) setState(() { _reading = data; _error = null; });
    } catch (error) {
      if (mounted) setState(() => _error = error.toString());
    } finally {
      _refreshing = false;
    }
  }

  @override
  void dispose() {
    _timer?.cancel();
    _client?.close(force: true);
    _endpointController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final p = Theme.of(context).strata;
    final status = _reading?['status'] as String? ?? 'WAITING';
    final score = _reading?['score'];
    final updated = _reading?['updated_at_unix_s'];
    final updatedText = updated is num
        ? DateTime.fromMillisecondsSinceEpoch(updated.toInt() * 1000).toLocal().toString()
        : 'No live prediction yet';
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(16, 10, 8, 10),
          child: Row(children: [
            Expanded(child: Text('Live demo', style: TextStyle(
              color: p.ink, fontSize: 17, fontWeight: FontWeight.w800))),
            const DemoChip(),
            const ThemeToggle(),
          ]),
        ),
        Expanded(
          child: ListView(padding: const EdgeInsets.fromLTRB(20, 8, 20, 24), children: [
            Row(children: [
              Expanded(child: TextField(
                controller: _endpointController,
                keyboardType: TextInputType.url,
                decoration: const InputDecoration(
                  labelText: 'Laptop API address',
                  hintText: 'http://192.168.1.10:8080',
                  border: OutlineInputBorder(),
                  isDense: true,
                ),
                onSubmitted: (value) {
                  _baseUrl = value.trim();
                  _refresh();
                },
              )),
              const SizedBox(width: 8),
              IconButton(
                tooltip: 'Connect to laptop',
                onPressed: () {
                  _baseUrl = _endpointController.text.trim();
                  _refresh();
                },
                icon: const Icon(Icons.refresh),
              ),
            ]),
            const SizedBox(height: 14),
            StrataCard(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Row(children: [
                Expanded(child: Text('LATEST WINDOW', style: TextStyle(
                  color: p.muted, fontSize: 10, fontWeight: FontWeight.w800, letterSpacing: 1))),
                Text(status, style: TextStyle(color: p.accent, fontWeight: FontWeight.w800)),
              ]),
              const SizedBox(height: 14),
              Text(score is num ? score.toStringAsFixed(4) : '—', style: TextStyle(
                color: p.ink, fontSize: 34, fontWeight: FontWeight.w800)),
              const SizedBox(height: 4),
              Text('Model threshold: ${_reading?['threshold'] ?? '—'}',
                style: TextStyle(color: p.muted, fontSize: 13)),
              const SizedBox(height: 16),
              Text('Piezo raw: ${_reading?['piezo_raw'] ?? '—'}',
                style: TextStyle(color: p.ink, fontSize: 13)),
              Text('ESP32-reported peak frequency (unit unverified): ${_reading?['piezo_reported_peak_frequency'] ?? '—'}',
                style: TextStyle(color: p.ink, fontSize: 13)),
              const SizedBox(height: 10),
              Text(updatedText, style: TextStyle(color: p.muted, fontSize: 11)),
              if (_error != null) ...[
                const SizedBox(height: 12),
                Text(_error!, style: TextStyle(color: p.muted, fontSize: 12)),
              ],
            ])),
            const SizedBox(height: 14),
            StrataCard(child: Text(
              'Synthetic-trained two-sensor model. It uses the three linear-acceleration axes and piezoVal; latestPeakFreq is telemetry only. Live scores are experimental and are not validated for real rock cracks, mine conditions, or safety decisions. The ESP32 connects to the laptop over USB; this Android screen receives the latest result over the same Wi-Fi/LAN.',
              style: TextStyle(color: p.muted, fontSize: 12, height: 1.5),
            )),
          ]),
        ),
      ],
    );
  }
}

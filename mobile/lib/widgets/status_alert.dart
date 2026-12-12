import 'dart:ui' as ui;

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../data/live_repository.dart';
import '../theme.dart';

const MethodChannel _alertChannel = MethodChannel('urfs/alert');

Future<void> playAlertSound() async {
  try {
    // Timeout guard: a hung channel must never delay the visual alert.
    await _alertChannel
        .invokeMethod<void>('playAlert')
        .timeout(const Duration(milliseconds: 800), onTimeout: () {});
  } on PlatformException {
    // Sound is best-effort; the visual alert still shows.
  } on MissingPluginException {
    // Desktop/test environments have no native player.
  }
}

Future<void> stopAlertSound() async {
  try {
    await _alertChannel
        .invokeMethod<void>('stopAlert')
        .timeout(const Duration(milliseconds: 800), onTimeout: () {});
  } on PlatformException {
    // Ignore: nothing to stop if playback never started.
  } on MissingPluginException {
    // Desktop/test environments have no native player.
  }
}

/// iOS-style system alert: frosted glass card, centred text, single
/// dismiss action. Shown over the lock screen (see MainActivity flags)
/// with the phone's default ringtone looped until dismissed.
class StatusAlertDialog extends StatelessWidget {
  const StatusAlertDialog({super.key, required this.alert});

  final LiveAlert alert;

  @override
  Widget build(BuildContext context) {
    final p = Theme.of(context).strata;
    final critical = alert.health == LiveHealth.critical;
    final color = critical ? Theme.of(context).colorScheme.error : p.gold;
    final title = critical ? 'Critical' : 'Warning';
    final codeText = alert.statusCode == null
        ? ''
        : ' (status ${alert.statusCode})';

    return Dialog(
      insetPadding: const EdgeInsets.symmetric(horizontal: 36),
      backgroundColor: Colors.transparent,
      elevation: 0,
      child: ClipRRect(
        borderRadius: BorderRadius.circular(28),
        child: BackdropFilter(
          filter: ui.ImageFilter.blur(sigmaX: 18, sigmaY: 18),
          child: Container(
            color: p.surface.withValues(alpha: 0.85),
            padding: const EdgeInsets.fromLTRB(24, 24, 24, 8),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                Container(
                  width: 52,
                  height: 52,
                  decoration: BoxDecoration(
                    color: color.withValues(alpha: 0.16),
                    shape: BoxShape.circle,
                  ),
                  child: Icon(
                    Icons.warning_amber_rounded,
                    color: color,
                    size: 28,
                  ),
                ),
                const SizedBox(height: 14),
                Text(
                  title,
                  textAlign: TextAlign.center,
                  style: TextStyle(
                    color: p.ink,
                    fontSize: 20,
                    fontWeight: FontWeight.w700,
                  ),
                ),
                const SizedBox(height: 6),
                Text(
                  'Live stream changed to ${alert.health.label}$codeText. '
                  'Check the Advanced screen.',
                  textAlign: TextAlign.center,
                  style: TextStyle(color: p.muted, fontSize: 14, height: 1.4),
                ),
                const SizedBox(height: 18),
                Divider(height: 1, color: p.border),
                TextButton(
                  onPressed: () => Navigator.of(context).pop(),
                  style: TextButton.styleFrom(
                    minimumSize: const Size(double.infinity, 48),
                  ),
                  child: Text(
                    'Dismiss',
                    style: TextStyle(
                      color: p.accent,
                      fontSize: 16,
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

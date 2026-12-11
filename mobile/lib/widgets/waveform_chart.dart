import 'dart:math' as math;

import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';

import '../data/live_repository.dart';
import '../theme.dart';

/// ax/ay/az line graph for one live window. Shared scale across axes so
/// relative amplitudes stay comparable; empty state when the serving
/// backend has no waveform yet.
class WaveformChart extends StatelessWidget {
  const WaveformChart({super.key, required this.reading, this.height = 110});

  final LiveReading? reading;
  final double height;

  @override
  Widget build(BuildContext context) {
    final p = Theme.of(context).strata;
    final series = <(String, Color, List<double>?)>[
      ('ax', p.accent, reading?.waveformAx),
      ('ay', p.gold, reading?.waveformAy),
      ('az', p.success, reading?.waveformAz),
    ];
    final hasData = series.any((s) => (s.$3?.length ?? 0) >= 2);

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      mainAxisSize: MainAxisSize.min,
      children: [
        Row(
          children: [
            for (final (label, color, data) in series) ...[
              Container(
                width: 14,
                height: 3,
                decoration: BoxDecoration(
                  color: (data?.length ?? 0) >= 2 ? color : p.border,
                  borderRadius: BorderRadius.circular(2),
                ),
              ),
              const SizedBox(width: 5),
              Text(
                label,
                style: TextStyle(
                  color: p.muted,
                  fontSize: 10,
                  fontWeight: FontWeight.w700,
                ),
              ),
              const SizedBox(width: 12),
            ],
          ],
        ),
        const SizedBox(height: 8),
        SizedBox(
          height: height,
          width: double.infinity,
          child: AnimatedSwitcher(
            duration: const Duration(milliseconds: 250),
            child: hasData
                ? SizedBox.expand(
                    key: const ValueKey('waveform-data'),
                    child: CustomPaint(
                      painter: _WaveformPainter(
                        series: series,
                        gridColor: p.mapGrid,
                        zeroColor: p.border,
                      ),
                    ),
                  )
                : Center(
                    key: const ValueKey('waveform-empty'),
                    child: Text(
                      'No live prediction yet',
                      style: TextStyle(color: p.muted, fontSize: 11),
                    ),
                  ),
          ),
        ),
      ],
    );
  }
}

class _WaveformPainter extends CustomPainter {
  const _WaveformPainter({
    required this.series,
    required this.gridColor,
    required this.zeroColor,
  });

  final List<(String, Color, List<double>?)> series;
  final Color gridColor;
  final Color zeroColor;

  @override
  void paint(Canvas canvas, Size size) {
    final present = series
        .map((s) => (s.$2, s.$3))
        .where((s) => (s.$2?.length ?? 0) >= 2)
        .toList();
    if (present.isEmpty) return;

    var minY = double.infinity;
    var maxY = double.negativeInfinity;
    for (final (_, values) in present) {
      for (final v in values!) {
        minY = math.min(minY, v);
        maxY = math.max(maxY, v);
      }
    }
    var range = maxY - minY;
    if (range <= 0) range = 1;
    minY -= range * 0.12;
    maxY += range * 0.12;
    range = maxY - minY;

    double yFor(double v) => size.height - (v - minY) / range * size.height;

    final gridPaint = Paint()
      ..color = gridColor
      ..strokeWidth = 1;
    for (var i = 1; i < 4; i++) {
      final y = size.height * i / 4;
      canvas.drawLine(Offset(0, y), Offset(size.width, y), gridPaint);
    }
    if (minY < 0 && maxY > 0) {
      final zeroPaint = Paint()
        ..color = zeroColor
        ..strokeWidth = 1.2;
      final y = yFor(0);
      canvas.drawLine(Offset(0, y), Offset(size.width, y), zeroPaint);
    }

    for (final (color, values) in present) {
      final paint = Paint()
        ..color = color
        ..style = PaintingStyle.stroke
        ..strokeWidth = 1.8
        ..strokeCap = StrokeCap.round
        ..strokeJoin = StrokeJoin.round;
      final path = Path();
      for (var i = 0; i < values!.length; i++) {
        final x = values.length == 1
            ? 0.0
            : i / (values.length - 1) * size.width;
        final y = yFor(values[i]);
        if (i == 0) {
          path.moveTo(x, y);
        } else {
          path.lineTo(x, y);
        }
      }
      canvas.drawPath(path, paint);
    }
  }

  @override
  bool shouldRepaint(_WaveformPainter oldDelegate) {
    if (oldDelegate.series.length != series.length) return true;
    for (var i = 0; i < series.length; i++) {
      if (!listEquals(series[i].$3, oldDelegate.series[i].$3)) return true;
    }
    return oldDelegate.gridColor != gridColor;
  }
}

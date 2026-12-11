import 'dart:math' as math;
import 'dart:ui' as ui;

import 'package:flutter/material.dart';

import '../data/models.dart';
import '../theme.dart';

/// Tunnel-map coordinate space. All painter geometry is authored in this
/// 360 x 360 space and scaled to fit whatever size it is painted at.
const double tunnelMapSize = 360;

const Offset _junction = Offset(136, 178);
const Offset _primaryEnd = Offset(326, 50);

Offset _pointFor(Probe probe) => Offset(probe.mapX, probe.mapY);

Paint _stroke(Color color, double width) => Paint()
  ..color = color
  ..style = PaintingStyle.stroke
  ..strokeWidth = width
  ..strokeCap = StrokeCap.round
  ..strokeJoin = StrokeJoin.round;

class TunnelMapPainter extends CustomPainter {
  TunnelMapPainter({
    required this.probes,
    required this.selectedId,
    required this.palette,
  });

  final List<Probe> probes;
  final String? selectedId;
  final StrataPalette palette;

  Probe? _byId(String id) {
    for (final probe in probes) {
      if (probe.id == id) return probe;
    }
    return null;
  }

  void _dashed(Canvas canvas, Path path, Paint paint, double dash, double gap) {
    for (final metric in path.computeMetrics()) {
      var distance = 0.0;
      while (distance < metric.length) {
        final segment = metric.extractPath(
          distance,
          math.min(distance + dash, metric.length),
        );
        canvas.drawPath(segment, paint);
        distance += dash + gap;
      }
    }
  }

  /// Device number centred inside its marker disc.
  void _number(Canvas canvas, Probe probe, Offset center) {
    final painter = TextPainter(
      text: TextSpan(
        text: '${probe.number}',
        style: TextStyle(
          color: palette.ink,
          fontSize: 10,
          fontWeight: FontWeight.w800,
        ),
      ),
      textAlign: TextAlign.center,
      textDirection: ui.TextDirection.ltr,
    )..layout(maxWidth: 40);
    painter.paint(
      canvas,
      Offset(center.dx - painter.width / 2, center.dy - painter.height / 2),
    );
  }

  void _chevron(Canvas canvas, Offset center, double angle) {
    canvas.save();
    canvas.translate(center.dx, center.dy);
    canvas.rotate(angle);
    final path = Path()
      ..moveTo(-3, -4.5)
      ..lineTo(3.5, 0)
      ..lineTo(-3, 4.5);
    canvas.drawPath(path, _stroke(palette.gold, 2));
    canvas.restore();
  }

  @override
  void paint(Canvas canvas, Size size) {
    canvas.save();
    canvas.scale(size.width / tunnelMapSize, size.height / tunnelMapSize);

    // Faint survey grid.
    final gridPaint = _stroke(palette.mapGrid, 1);
    for (var i = 0; i <= 360; i += 36) {
      canvas.drawLine(
        Offset(i.toDouble(), 0),
        Offset(i.toDouble(), tunnelMapSize),
        gridPaint,
      );
      canvas.drawLine(
        Offset(0, i.toDouble()),
        Offset(tunnelMapSize, i.toDouble()),
        gridPaint,
      );
    }

    final p01 = _byId('p01');
    final p02 = _byId('p02');
    final p03 = _byId('p03');
    final start = p01 == null ? const Offset(46, 302) : _pointFor(p01);
    final mid = p02 == null ? const Offset(200, 120) : _pointFor(p02);
    final endMarker = p03 == null ? const Offset(320, 56) : _pointFor(p03);
    // The drawn primary continues a touch past the last marker.
    final primaryEnd = endMarker + (_primaryEnd - const Offset(320, 56));

    // Grey access branches (underlay).
    final westBranch = Path()
      ..moveTo(34, 210)
      ..quadraticBezierTo(82, 234, 126, 260);
    canvas.drawPath(westBranch, _stroke(palette.mapAccess, 7));
    final southWestBranch = Path()
      ..moveTo(88, 266)
      ..quadraticBezierTo(106, 284, 124, 300);
    canvas.drawPath(southWestBranch, _stroke(palette.mapAccess, 6));
    final eastBranch = Path()
      ..moveTo(mid.dx, mid.dy)
      ..quadraticBezierTo(mid.dx + 52, mid.dy + 44, 316, 158);
    canvas.drawPath(eastBranch, _stroke(palette.mapAccess, 7));

    // Dashed south-east access path with a small gold marker part-way.
    final southEast = Path()
      ..moveTo(_junction.dx, _junction.dy)
      ..quadraticBezierTo(212, 214, 262, 250)
      ..quadraticBezierTo(298, 278, 338, 308);
    _dashed(canvas, southEast, _stroke(palette.mapAccessDash, 5), 7, 6);
    canvas.drawCircle(const Offset(262, 250), 4, Paint()..color = palette.gold);

    // Primary route.
    final primary = Path()
      ..moveTo(start.dx, start.dy)
      ..quadraticBezierTo(92, 228, _junction.dx, _junction.dy)
      ..quadraticBezierTo(168, 140, mid.dx, mid.dy)
      ..quadraticBezierTo(262, 86, primaryEnd.dx, primaryEnd.dy);
    canvas.drawPath(primary, _stroke(palette.accent, 5));

    // Gold dashed access spur dropping into the junction.
    final spur = Path()
      ..moveTo(150, 80)
      ..quadraticBezierTo(140, 128, _junction.dx, _junction.dy);
    _dashed(canvas, spur, _stroke(palette.gold, 3.5), 6, 5);

    // Direction ticks along the primary alignment.
    _chevron(canvas, const Offset(196, 116), -0.7);
    _chevron(canvas, const Offset(166, 168), -0.7);

    // Junction node.
    canvas.drawCircle(_junction, 5.5, Paint()..color = palette.surface);
    canvas.drawCircle(_junction, 5.5, _stroke(palette.accent, 2));
    canvas.drawCircle(_junction, 2, Paint()..color = palette.accent);

    // Numbered device markers (1, 2, 3).
    for (final probe in probes) {
      final point = _pointFor(probe);
      if (probe.id == selectedId) {
        canvas.drawCircle(point, 14, _stroke(palette.accentSoft, 2.5));
      }
      canvas.drawCircle(point, 10, Paint()..color = palette.gold);
      canvas.drawCircle(point, 10, _stroke(palette.ink, 1.8));
      _number(canvas, probe, point);
    }

    canvas.restore();
  }

  @override
  bool shouldRepaint(TunnelMapPainter oldDelegate) {
    return oldDelegate.probes != probes ||
        oldDelegate.selectedId != selectedId ||
        oldDelegate.palette.background != palette.background;
  }
}

/// Pannable + pinch-zoomable tunnel map with animated zoom transitions.
///
/// - Drag to pan, pinch (or the +/- controls) to zoom, FIT button resets.
/// - Tapping near a device marker reports it through [onProbeTap].
/// - [InteractiveTunnelMapState.zoomToProbe] animates to a close-up;
///   [InteractiveTunnelMapState.fitToView] animates back and calls [onFit].
/// - When [focusProbe] is set, the initial transform centres on that probe.
class InteractiveTunnelMap extends StatefulWidget {
  const InteractiveTunnelMap({
    super.key,
    required this.probes,
    required this.selectedId,
    required this.onProbeTap,
    this.onFit,
    this.showControls = true,
    this.showCompass = true,
    this.focusProbe,
  });

  final List<Probe> probes;
  final String? selectedId;
  final ValueChanged<Probe> onProbeTap;

  /// Called after a fit/reset (parent clears its focus stage).
  final VoidCallback? onFit;
  final bool showControls;
  final bool showCompass;
  final Probe? focusProbe;

  @override
  InteractiveTunnelMapState createState() => InteractiveTunnelMapState();
}

class InteractiveTunnelMapState extends State<InteractiveTunnelMap>
    with SingleTickerProviderStateMixin {
  final TransformationController _controller = TransformationController();
  late final AnimationController _anim = AnimationController(
    vsync: this,
    duration: const Duration(milliseconds: 350),
  );
  Animation<Matrix4>? _matrixAnim;
  Size? _viewport;
  bool _initialApplied = false;

  @override
  void initState() {
    super.initState();
    _anim.addListener(() {
      final anim = _matrixAnim;
      if (mounted && anim != null) _controller.value = anim.value;
    });
  }

  @override
  void didUpdateWidget(InteractiveTunnelMap oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.focusProbe?.id != widget.focusProbe?.id) {
      _initialApplied = false;
    }
  }

  @override
  void dispose() {
    _anim.dispose();
    _controller.dispose();
    super.dispose();
  }

  double get _fitScale {
    final v = _viewport;
    if (v == null || v.isEmpty) return 1;
    return math.min(v.width / tunnelMapSize, v.height / tunnelMapSize);
  }

  double get _currentScale {
    final determinant = _controller.value.determinant();
    return determinant > 0 ? math.pow(determinant, 1 / 3).toDouble() : 1.0;
  }

  Matrix4 _fitMatrix() {
    final v = _viewport!;
    final scale = _fitScale;
    final tx = (v.width - tunnelMapSize * scale) / 2;
    final ty = (v.height - tunnelMapSize * scale) / 2;
    return Matrix4.identity()
      ..translateByDouble(tx, ty, 0, 1)
      ..scaleByDouble(scale, scale, 1, 1);
  }

  Matrix4 _focusMatrix(Probe probe, double factor, {double dy = 0}) {
    final v = _viewport!;
    final scale = (_fitScale * factor).clamp(_fitScale, 4.0);
    final tx = v.width / 2 - probe.mapX * scale;
    final ty = v.height / 2 + dy - probe.mapY * scale;
    return Matrix4.identity()
      ..translateByDouble(tx, ty, 0, 1)
      ..scaleByDouble(scale, scale, 1, 1);
  }

  void _animateTo(Matrix4 target) {
    _matrixAnim = Matrix4Tween(
      begin: _controller.value.clone(),
      end: target,
    ).animate(CurvedAnimation(parent: _anim, curve: Curves.easeInOutCubic));
    _anim.forward(from: 0);
  }

  /// Reset so the whole tunnel network fits the viewport.
  void fitToView() {
    if (_viewport == null) return;
    _animateTo(_fitMatrix());
    widget.onFit?.call();
  }

  /// Animated close-up centred on [probe] (`factor` × the fit scale).
  void zoomToProbe(Probe probe, {double factor = 1.9}) {
    if (_viewport == null) return;
    final dy = -(_viewport!.height * 0.10);
    _animateTo(_focusMatrix(probe, factor, dy: dy));
  }

  /// Initial focus (detail page). Animated like every other move: a
  /// one-shot direct assignment before layout settles does not stick.
  void _applyFocus(Probe probe) {
    if (_viewport == null) return;
    _animateTo(_focusMatrix(probe, 1.6));
  }

  void _zoomBy(double factor) {
    final v = _viewport;
    if (v == null) return;
    final current = _currentScale;
    final next = (current * factor).clamp(0.3, 4.0);
    final ratio = next / current;
    final focal = Offset(v.width / 2, v.height / 2);
    final zoom = Matrix4.identity()
      ..translateByDouble(focal.dx, focal.dy, 0, 1)
      ..scaleByDouble(ratio, ratio, 1, 1)
      ..translateByDouble(-focal.dx, -focal.dy, 0, 1);
    _animateTo(zoom * _controller.value.clone());
  }

  void _handleTap(TapUpDetails details) {
    final pos = details.localPosition;
    Probe? nearest;
    // ~36px on screen at any zoom.
    var nearestDistance = 36.0 / _currentScale;
    for (final probe in widget.probes) {
      final distance = (Offset(probe.mapX, probe.mapY) - pos).distance;
      if (distance < nearestDistance) {
        nearestDistance = distance;
        nearest = probe;
      }
    }
    if (nearest != null) widget.onProbeTap(nearest);
  }

  @override
  Widget build(BuildContext context) {
    final palette = Theme.of(context).strata;
    return LayoutBuilder(
      builder: (context, constraints) {
        _viewport = constraints.biggest;
        if (!_initialApplied) {
          _initialApplied = true;
          // Second frame: the first post-frame can run before the sheet
          // (safe area / bottom nav / IndexedStack) has settled the
          // viewport size, which would bake a wrong fit translation.
          WidgetsBinding.instance.addPostFrameCallback((_) {
            WidgetsBinding.instance.addPostFrameCallback((_) {
              if (!mounted || _viewport == null) return;
              final focus = widget.focusProbe;
              if (focus != null) {
                _applyFocus(focus);
              } else {
                // Animated (not a direct assignment): a one-shot set
                // before the viewer's first settled layout does not stick.
                _animateTo(_fitMatrix());
              }
            });
          });
        }
        return Stack(
          children: [
            InteractiveViewer(
              transformationController: _controller,
              constrained: false,
              onInteractionStart: (_) => _anim.stop(),
              minScale: 0.3,
              maxScale: 4,
              boundaryMargin: const EdgeInsets.all(120),
              clipBehavior: Clip.hardEdge,
              panEnabled: true,
              scaleEnabled: true,
              child: GestureDetector(
                behavior: HitTestBehavior.opaque,
                onTapUp: _handleTap,
                child: SizedBox(
                  width: tunnelMapSize,
                  height: tunnelMapSize,
                  child: CustomPaint(
                    painter: TunnelMapPainter(
                      probes: widget.probes,
                      selectedId: widget.selectedId,
                      palette: palette,
                    ),
                  ),
                ),
              ),
            ),
            if (widget.showCompass)
              Positioned(
                top: 10,
                right: 10,
                child: Container(
                  width: 34,
                  height: 34,
                  decoration: BoxDecoration(
                    color: palette.surface,
                    shape: BoxShape.circle,
                    border: Border.all(color: palette.border),
                  ),
                  child: Column(
                    mainAxisAlignment: MainAxisAlignment.center,
                    children: [
                      Text(
                        'N',
                        style: TextStyle(
                          color: palette.ink,
                          fontSize: 9,
                          fontWeight: FontWeight.w800,
                        ),
                      ),
                      Icon(Icons.arrow_upward, size: 11, color: palette.accent),
                    ],
                  ),
                ),
              ),
            if (widget.showControls)
              Positioned(
                right: 10,
                top: _viewport == null ? 120 : _viewport!.height / 2 - 72,
                child: Container(
                  decoration: BoxDecoration(
                    color: palette.surface,
                    borderRadius: BorderRadius.circular(14),
                    border: Border.all(color: palette.border),
                  ),
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      IconButton(
                        tooltip: 'Zoom in',
                        icon: const Icon(Icons.add, size: 20),
                        color: palette.ink,
                        onPressed: () => _zoomBy(1.35),
                      ),
                      Divider(height: 1, color: palette.border),
                      IconButton(
                        tooltip: 'Zoom out',
                        icon: const Icon(Icons.remove, size: 20),
                        color: palette.ink,
                        onPressed: () => _zoomBy(1 / 1.35),
                      ),
                      Divider(height: 1, color: palette.border),
                      IconButton(
                        tooltip: 'Fit view',
                        icon: const Icon(Icons.fit_screen, size: 20),
                        color: palette.ink,
                        onPressed: fitToView,
                      ),
                    ],
                  ),
                ),
              ),
          ],
        );
      },
    );
  }
}

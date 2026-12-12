import 'dart:math' as math;
import 'dart:ui' as ui;

import 'package:flutter/material.dart';

import '../data/models.dart';
import '../theme.dart';

/// Tunnel-map coordinate space: portrait 360 x 640, matching a phone
/// viewport so the whole route fills the screen at fit zoom. All painter
/// geometry is authored in this space and scaled to the painted size.
const double tunnelMapSize = 360;
const double tunnelMapHeight = 640;

/// Which map is shown: the route schematic or the mine plan.
enum MapKind { route, minePlan }

/// Mine-plan world width (height shares [tunnelMapHeight]).
const double tunnelPlanSize = 420;

/// Device position in the selected map's coordinate space.
Offset probePointFor(Probe probe, MapKind kind) {
  return switch (kind) {
    MapKind.route => Offset(probe.mapX, probe.mapY),
    MapKind.minePlan => switch (probe.number) {
      1 => const Offset(105, 430),
      2 => const Offset(250, 290),
      3 => const Offset(330, 150),
      _ => const Offset(210, 320),
    },
  };
}

/// Map rendering variants cycled by the LAYERS control.
enum TunnelMapStyle {
  /// Grid, primary route and all access branches.
  standard,

  /// Primary route emphasised; access branches ghosted.
  focus,

  /// Primary route only, no grid.
  minimal,
}

const Offset _junctionLow = Offset(138, 372);
const Offset _junctionHigh = Offset(262, 158);

Offset _pointFor(Probe probe) => Offset(probe.mapX, probe.mapY);

Paint _stroke(Color color, double width) => Paint()
  ..color = color
  ..style = PaintingStyle.stroke
  ..strokeWidth = width
  ..strokeCap = StrokeCap.round
  ..strokeJoin = StrokeJoin.round;

void _drawDashed(
  Canvas canvas,
  Path path,
  Paint paint,
  double dash,
  double gap, {
  double shift = 0,
}) {
  final cycle = dash + gap;
  final offset = shift % cycle;
  for (final metric in path.computeMetrics()) {
    var distance = -offset;
    while (distance < metric.length) {
      final start = math.max(distance, 0.0);
      final end = math.min(distance + dash, metric.length);
      if (end > start) {
        canvas.drawPath(metric.extractPath(start, end), paint);
      }
      distance += cycle;
    }
  }
}

/// Device number centred inside its marker disc.
void _drawDeviceNumber(
  Canvas canvas,
  Probe probe,
  Offset center,
  StrataPalette palette,
) {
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

void _drawLabel(
  Canvas canvas,
  String text,
  Offset pos,
  Color color, {
  double size = 9,
  double angle = 0,
}) {
  final painter = TextPainter(
    text: TextSpan(
      text: text,
      style: TextStyle(
        color: color,
        fontSize: size,
        fontWeight: FontWeight.w700,
        letterSpacing: 0.8,
      ),
    ),
    textDirection: ui.TextDirection.ltr,
  )..layout(maxWidth: 240);
  canvas.save();
  canvas.translate(pos.dx, pos.dy);
  if (angle != 0) canvas.rotate(angle);
  painter.paint(canvas, Offset.zero);
  canvas.restore();
}

class TunnelMapPainter extends CustomPainter {
  TunnelMapPainter({
    required this.probes,
    required this.selectedId,
    required this.palette,
    required this.pulse,
    this.style = TunnelMapStyle.standard,
  });

  final List<Probe> probes;
  final String? selectedId;
  final StrataPalette palette;

  /// 0..1 repeating pulse driving the selected-marker ring and dash flow.
  /// Read in [paint] so the repaint listenable animates without rebuilds.
  final Animation<double> pulse;
  final TunnelMapStyle style;

  void _dashed(
    Canvas canvas,
    Path path,
    Paint paint,
    double dash,
    double gap, {
    double shift = 0,
  }) => _drawDashed(canvas, path, paint, dash, gap, shift: shift);

  void _number(Canvas canvas, Probe probe, Offset center) =>
      _drawDeviceNumber(canvas, probe, center, palette);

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
    canvas.scale(size.width / tunnelMapSize, size.height / tunnelMapHeight);
    final t = pulse.value;

    // Faint survey grid (hidden in minimal style).
    if (style != TunnelMapStyle.minimal) {
      final gridAlpha = style == TunnelMapStyle.focus ? 0.5 : 1.0;
      final gridPaint = _stroke(
        palette.mapGrid.withValues(alpha: gridAlpha),
        1,
      );
      for (var x = 0; x <= tunnelMapSize; x += 36) {
        canvas.drawLine(
          Offset(x.toDouble(), 0),
          Offset(x.toDouble(), tunnelMapHeight),
          gridPaint,
        );
      }
      for (var y = 0; y <= tunnelMapHeight; y += 36) {
        canvas.drawLine(
          Offset(0, y.toDouble()),
          Offset(tunnelMapSize, y.toDouble()),
          gridPaint,
        );
      }
    }

    // Probes are ordered P-01, P-02, P-03 for the selected mine.
    final start = probes.isNotEmpty
        ? _pointFor(probes[0])
        : const Offset(48, 548);
    final mid = probes.length > 1
        ? _pointFor(probes[1])
        : const Offset(208, 252);
    final endMarker = probes.length > 2
        ? _pointFor(probes[2])
        : const Offset(320, 72);
    // The drawn primary continues a touch past the last marker.
    final primaryEnd = endMarker + const Offset(6, -22);

    // Access branches, ghosted in focus style, hidden in minimal style.
    final accessAlpha = switch (style) {
      TunnelMapStyle.standard => 1.0,
      TunnelMapStyle.focus => 0.35,
      TunnelMapStyle.minimal => 0.0,
    };
    if (accessAlpha > 0) {
      final accessPaint = _stroke(
        palette.mapAccess.withValues(alpha: accessAlpha),
        7,
      );
      // West spur crossing the lower primary.
      final westBranch = Path()
        ..moveTo(34, 452)
        ..quadraticBezierTo(84, 482, 126, 512);
      canvas.drawPath(westBranch, accessPaint);
      // Short south stub below the west spur.
      final southStub = Path()
        ..moveTo(122, 586)
        ..quadraticBezierTo(92, 606, 58, 618);
      canvas.drawPath(
        southStub,
        _stroke(palette.mapAccess, 6)
          ..color = palette.mapAccess.withValues(alpha: accessAlpha),
      );
      // East gallery branch off device 2.
      final eastBranch = Path()
        ..moveTo(mid.dx, mid.dy)
        ..quadraticBezierTo(mid.dx + 60, mid.dy + 48, 330, 318);
      canvas.drawPath(eastBranch, accessPaint);
      // East service loop: high junction down to the east branch end,
      // closing a loop with the primary (2 -> high junction).
      final eastLoop = Path()
        ..moveTo(_junctionHigh.dx, _junctionHigh.dy)
        ..quadraticBezierTo(328, 205, 336, 300)
        ..quadraticBezierTo(338, 312, 330, 318);
      canvas.drawPath(eastLoop, accessPaint);
    }

    // Dashed lower-drift path (animated flow) with a gold marker part-way.
    if (style != TunnelMapStyle.minimal) {
      final dashAlpha = style == TunnelMapStyle.focus ? 0.5 : 1.0;
      final southEast = Path()
        ..moveTo(_junctionLow.dx, _junctionLow.dy)
        ..quadraticBezierTo(205, 425, 255, 470)
        ..quadraticBezierTo(300, 515, 338, 560);
      _dashed(
        canvas,
        southEast,
        _stroke(palette.mapAccessDash.withValues(alpha: dashAlpha), 5),
        9,
        7,
        shift: t * 32,
      );
      canvas.drawCircle(
        const Offset(255, 470),
        4,
        Paint()..color = palette.gold.withValues(alpha: dashAlpha),
      );

      // Gold dashed north spur dropping into the low junction.
      final spur = Path()
        ..moveTo(150, 118)
        ..quadraticBezierTo(134, 240, _junctionLow.dx, _junctionLow.dy);
      _dashed(
        canvas,
        spur,
        _stroke(palette.gold.withValues(alpha: dashAlpha), 3.5),
        7,
        6,
        shift: -t * 26,
      );
    }

    // Primary route: device 1 -> low junction -> device 2 -> high
    // junction -> device 3.
    final primary = Path()
      ..moveTo(start.dx, start.dy)
      ..quadraticBezierTo(92, 452, _junctionLow.dx, _junctionLow.dy)
      ..quadraticBezierTo(172, 305, mid.dx, mid.dy)
      ..quadraticBezierTo(238, 200, _junctionHigh.dx, _junctionHigh.dy)
      ..quadraticBezierTo(292, 110, primaryEnd.dx, primaryEnd.dy);
    canvas.drawPath(primary, _stroke(palette.accent, 5));

    // Direction ticks along the primary alignment.
    _chevron(canvas, const Offset(196, 148), -0.7);
    _chevron(canvas, const Offset(168, 312), -0.7);

    // Junction nodes.
    for (final junction in [_junctionLow, _junctionHigh]) {
      canvas.drawCircle(junction, 5.5, Paint()..color = palette.surface);
      canvas.drawCircle(junction, 5.5, _stroke(palette.accent, 2));
      canvas.drawCircle(junction, 2, Paint()..color = palette.accent);
    }

    // Numbered device markers (1, 2, 3); selected gets a pulse ring.
    for (final probe in probes) {
      final point = _pointFor(probe);
      if (probe.id == selectedId) {
        canvas.drawCircle(point, 14, _stroke(palette.accentSoft, 2.5));
        canvas.drawCircle(
          point,
          14 + 12 * t,
          _stroke(palette.accentSoft.withValues(alpha: (1 - t) * 0.55), 2.5),
        );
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
        oldDelegate.style != style ||
        oldDelegate.pulse.value != pulse.value ||
        oldDelegate.palette.background != palette.background;
  }
}

/// Top-down mine plan: level drifts at LV 280/260/240, crosscuts, a
/// zigzag ramp, vent raise and stope blocks. Device markers sit on
/// their levels; the selected device's level is highlighted.
class MinePlanPainter extends CustomPainter {
  MinePlanPainter({
    required this.probes,
    required this.selectedId,
    required this.palette,
    required this.pulse,
    this.style = TunnelMapStyle.standard,
  });

  final List<Probe> probes;
  final String? selectedId;
  final StrataPalette palette;
  final Animation<double> pulse;
  final TunnelMapStyle style;

  static const _levels = [150.0, 290.0, 430.0];
  static const _crosscuts = [110.0, 250.0, 330.0];
  static const _stopes = [
    Rect.fromLTWH(150, 114, 66, 24),
    Rect.fromLTWH(262, 114, 58, 24),
    Rect.fromLTWH(124, 254, 62, 24),
    Rect.fromLTWH(296, 254, 52, 24),
    Rect.fromLTWH(176, 394, 68, 24),
    Rect.fromLTWH(282, 394, 52, 24),
  ];
  static const _rampPoints = [
    Offset(66, 566),
    Offset(150, 500),
    Offset(110, 430),
    Offset(190, 360),
    Offset(250, 290),
    Offset(210, 210),
    Offset(180, 140),
    Offset(150, 84),
  ];

  double? get _selectedLevelY {
    for (final probe in probes) {
      if (probe.id == selectedId) {
        return switch (probe.number) {
          1 => 430.0,
          2 => 290.0,
          3 => 150.0,
          _ => null,
        };
      }
    }
    return null;
  }

  @override
  void paint(Canvas canvas, Size size) {
    canvas.save();
    canvas.scale(size.width / tunnelPlanSize, size.height / tunnelMapHeight);
    final t = pulse.value;
    final selectedY = _selectedLevelY;
    final minimal = style == TunnelMapStyle.minimal;
    final focus = style == TunnelMapStyle.focus;

    // Level boundary (dashed).
    if (!minimal) {
      final boundary = Path()
        ..addRRect(
          RRect.fromRectAndRadius(
            const Rect.fromLTWH(28, 36, 364, 568),
            const Radius.circular(16),
          ),
        );
      _drawDashed(
        canvas,
        boundary,
        _stroke(palette.mapAccessDash, 2),
        7,
        6,
        shift: t * 13,
      );
    }

    // Stope blocks above each drift.
    if (!minimal) {
      final fillAlpha = focus ? 0.12 : 0.24;
      for (final rect in _stopes) {
        canvas.drawRRect(
          RRect.fromRectAndRadius(rect, const Radius.circular(3)),
          Paint()..color = palette.gold.withValues(alpha: fillAlpha),
        );
        canvas.drawRRect(
          RRect.fromRectAndRadius(rect, const Radius.circular(3)),
          _stroke(palette.gold.withValues(alpha: 0.65), 1.2),
        );
      }
    }

    // Drifts and crosscuts as pale tunnel bands.
    Paint tunnelPaint(double? levelY) {
      final highlighted = levelY != null && levelY == selectedY;
      final alpha = highlighted ? 1.0 : (focus ? 0.35 : 1.0);
      return _stroke(palette.mapTunnel.withValues(alpha: alpha), 20);
    }

    for (final y in _levels) {
      if (minimal && y != selectedY) continue;
      canvas.drawLine(Offset(70, y), Offset(350, y), tunnelPaint(y));
    }
    for (final x in _crosscuts) {
      canvas.drawLine(
        Offset(x, 150),
        Offset(x, 430),
        _stroke(palette.mapTunnel.withValues(alpha: focus ? 0.5 : 1.0), 16),
      );
    }
    // Highlight the selected device's level.
    if (selectedY != null) {
      canvas.drawLine(
        Offset(70, selectedY),
        Offset(350, selectedY),
        _stroke(palette.accent.withValues(alpha: 0.85), 20),
      );
    }

    // Ramp zigzag with an animated gold centreline.
    final ramp = Path();
    for (var i = 0; i < _rampPoints.length; i++) {
      if (i == 0) {
        ramp.moveTo(_rampPoints[i].dx, _rampPoints[i].dy);
      } else {
        ramp.lineTo(_rampPoints[i].dx, _rampPoints[i].dy);
      }
    }
    canvas.drawPath(
      ramp,
      _stroke(palette.mapAccess.withValues(alpha: minimal ? 0.6 : 1.0), 16),
    );
    _drawDashed(
      canvas,
      ramp,
      _stroke(palette.gold.withValues(alpha: 0.8), 2.5),
      7,
      6,
      shift: t * 39,
    );

    // Vent raise on the east boundary.
    if (!minimal) {
      for (final x in [356.0, 368.0]) {
        canvas.drawLine(
          Offset(x, 86),
          Offset(x, 430),
          _stroke(palette.accent, 3),
        );
      }
    }

    // Animated gold centrelines on the drifts.
    if (!minimal) {
      for (final y in _levels) {
        final line = Path()
          ..moveTo(74, y)
          ..lineTo(346, y);
        _drawDashed(
          canvas,
          line,
          _stroke(palette.gold.withValues(alpha: 0.55), 2),
          7,
          6,
          shift: t * 26,
        );
      }
    }

    if (!minimal) {
      _drawLabel(
        canvas,
        'LV 280',
        const Offset(70, 130),
        palette.muted,
        size: 10,
      );
      _drawLabel(
        canvas,
        'LV 260',
        const Offset(70, 270),
        palette.muted,
        size: 10,
      );
      _drawLabel(
        canvas,
        'LV 240',
        const Offset(70, 410),
        palette.muted,
        size: 10,
      );
      _drawLabel(canvas, 'VENT RAISE', const Offset(248, 66), palette.muted);
      _drawLabel(
        canvas,
        'RAMP',
        const Offset(92, 522),
        palette.gold,
        angle: -0.62,
      );
      _drawLabel(canvas, 'NORTH ACCESS', const Offset(70, 588), palette.muted);
      _drawLabel(canvas, 'EAST GALLERY', const Offset(272, 456), palette.muted);
    }

    // Device markers on their levels, selected gets the pulse ring.
    for (final probe in probes) {
      final point = probePointFor(probe, MapKind.minePlan);
      if (probe.id == selectedId) {
        canvas.drawCircle(point, 14, _stroke(palette.accentSoft, 2.5));
        canvas.drawCircle(
          point,
          14 + 12 * t,
          _stroke(palette.accentSoft.withValues(alpha: (1 - t) * 0.55), 2.5),
        );
      }
      canvas.drawCircle(point, 10, Paint()..color = palette.gold);
      canvas.drawCircle(point, 10, _stroke(palette.ink, 1.8));
      _drawDeviceNumber(canvas, probe, point, palette);
    }

    canvas.restore();
  }

  @override
  bool shouldRepaint(MinePlanPainter oldDelegate) {
    return oldDelegate.probes != probes ||
        oldDelegate.selectedId != selectedId ||
        oldDelegate.style != style ||
        oldDelegate.pulse.value != pulse.value ||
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
    this.style = TunnelMapStyle.standard,
    this.kind = MapKind.route,
    this.topInset = 0,
    this.controlsBottomInset = 12,
    this.showControls = true,
    this.showCompass = true,
    this.focusProbe,
  });

  final List<Probe> probes;
  final String? selectedId;
  final ValueChanged<Probe> onProbeTap;
  final TunnelMapStyle style;

  /// Which map geometry to render (route schematic or mine plan).
  final MapKind kind;

  /// Logical pixels reserved at the top (glass header overlay) when
  /// fitting/centring, so content is not hidden beneath it.
  final double topInset;

  /// Distance of the zoom-control cluster from the bottom edge
  /// (raised above overlay cards that cover the bottom-right corner).
  final double controlsBottomInset;

  /// Called after a fit/reset (parent clears its focus stage).
  final VoidCallback? onFit;
  final bool showControls;
  final bool showCompass;
  final Probe? focusProbe;

  @override
  InteractiveTunnelMapState createState() => InteractiveTunnelMapState();
}

class InteractiveTunnelMapState extends State<InteractiveTunnelMap>
    with TickerProviderStateMixin, WidgetsBindingObserver {
  final TransformationController _controller = TransformationController();
  late final AnimationController _anim = AnimationController(
    vsync: this,
    duration: const Duration(milliseconds: 350),
  );
  late final AnimationController _pulse = AnimationController(
    vsync: this,
    duration: const Duration(milliseconds: 1500),
  );
  Animation<Matrix4>? _matrixAnim;
  Size? _viewport;
  Size? _appliedViewport;
  bool _initialApplied = false;
  bool _initialSettled = false;

  @override
  void initState() {
    super.initState();
    _anim.addListener(() {
      final anim = _matrixAnim;
      if (mounted && anim != null) _controller.value = anim.value;
    });
    _anim.addStatusListener((status) {
      if (status == AnimationStatus.completed) _initialSettled = true;
    });
    _pulse.repeat();
    WidgetsBinding.instance.addObserver(this);
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    // If the initial fit animation never ran (e.g. launched behind the
    // lock screen), re-apply it once the app is visible again.
    if (state == AppLifecycleState.resumed && !_initialSettled) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (!mounted || _viewport == null) return;
        final focus = widget.focusProbe;
        if (focus != null) {
          _applyFocus(focus);
        } else {
          _animateTo(_fitMatrix());
        }
      });
    }
  }

  @override
  void didUpdateWidget(InteractiveTunnelMap oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.focusProbe?.id != widget.focusProbe?.id ||
        oldWidget.kind != widget.kind) {
      _initialApplied = false;
    }
  }

  double get _worldWidth =>
      widget.kind == MapKind.minePlan ? tunnelPlanSize : tunnelMapSize;
  double get _worldHeight => tunnelMapHeight;

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    _pulse.dispose();
    _anim.dispose();
    _controller.dispose();
    super.dispose();
  }

  double get _availableHeight {
    final v = _viewport;
    if (v == null) return 0;
    return math.max(0.0, v.height - widget.topInset);
  }

  double get _fitScale {
    final v = _viewport;
    if (v == null || v.isEmpty || _availableHeight <= 0) return 1;
    return math.min(v.width / _worldWidth, _availableHeight / _worldHeight);
  }

  double get _currentScale {
    final determinant = _controller.value.determinant();
    return determinant > 0 ? math.pow(determinant, 1 / 3).toDouble() : 1.0;
  }

  Matrix4 _fitMatrix() {
    final v = _viewport!;
    final scale = _fitScale;
    final tx = (v.width - _worldWidth * scale) / 2;
    final ty = widget.topInset + (_availableHeight - _worldHeight * scale) / 2;
    return Matrix4.identity()
      ..translateByDouble(tx, ty, 0, 1)
      ..scaleByDouble(scale, scale, 1, 1);
  }

  Matrix4 _focusMatrix(Probe probe, double factor, {double dy = 0}) {
    final v = _viewport!;
    final point = probePointFor(probe, widget.kind);
    final scale = (_fitScale * factor).clamp(_fitScale, 4.0);
    final tx = v.width / 2 - point.dx * scale;
    final ty = widget.topInset + _availableHeight / 2 + dy - point.dy * scale;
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
      final distance = (probePointFor(probe, widget.kind) - pos).distance;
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
        // Viewport changed after the initial fit (e.g. launched behind
        // the lock screen at a provisional size): fit again for real.
        if (_initialApplied &&
            _appliedViewport != null &&
            constraints.biggest != _appliedViewport) {
          _initialApplied = false;
        }
        if (!_initialApplied) {
          _initialApplied = true;
          // Second frame: the first post-frame can run before the sheet
          // (safe area / bottom nav / IndexedStack) has settled the
          // viewport size, which would bake a wrong fit translation.
          WidgetsBinding.instance.addPostFrameCallback((_) {
            WidgetsBinding.instance.addPostFrameCallback((_) {
              if (!mounted || _viewport == null) return;
              _appliedViewport = _viewport;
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
                  width: _worldWidth,
                  height: _worldHeight,
                  child: AnimatedBuilder(
                    animation: _pulse,
                    builder: (context, _) => CustomPaint(
                      painter: widget.kind == MapKind.minePlan
                          ? MinePlanPainter(
                              probes: widget.probes,
                              selectedId: widget.selectedId,
                              palette: palette,
                              pulse: _pulse,
                              style: widget.style,
                            )
                          : TunnelMapPainter(
                              probes: widget.probes,
                              selectedId: widget.selectedId,
                              palette: palette,
                              pulse: _pulse,
                              style: widget.style,
                            ),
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
                bottom: widget.controlsBottomInset,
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

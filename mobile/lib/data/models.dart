/// A tunnel probe as shown by the StrataWatch concept design.
///
/// All values used by the app today come from [DemoProbeSource]; there is no
/// live sensor feed behind this model yet. [isDemo] is kept on every instance
/// so the UI can (and must) label it as concept/demo data.
class Probe {
  const Probe({
    required this.id,
    required this.code,
    required this.name,
    required this.location,
    required this.mapX,
    required this.mapY,
    this.isDemo = true,
  });

  /// Stable id, e.g. `p01`.
  final String id;

  /// Display code, e.g. `P-01`.
  final String code;

  /// e.g. `North Face`.
  final String name;

  /// Where the probe sits along the route, e.g. `North access spur`.
  final String location;

  /// Position in the concept tunnel-map coordinate space (360 x 640).
  final double mapX;
  final double mapY;

  /// True while data is concept/demo data rather than a live reading.
  final bool isDemo;

  /// Marker/row number derived from the code (`P-02` → 2).
  int get number => int.tryParse(code.replaceAll(RegExp(r'\D'), '')) ?? 0;

  String get displayName => '$number · $name';
}

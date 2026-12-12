/// Mine sites shown by the app. Geometry and probe positions are
/// concept/demo data (see the SYNTHETIC DEMO ONLY label in the UI);
/// the live stream itself is the single shared backend/Supabase feed.
class MineSite {
  const MineSite({
    required this.id,
    required this.name,
    required this.region,
    required this.levelLabel,
  });

  final String id;
  final String name;
  final String region;
  final String levelLabel;
}

const List<MineSite> demoMines = [
  MineSite(
    id: 'm07',
    name: 'Mine 07',
    region: 'North Tunnel',
    levelLabel: 'Level 240',
  ),
  MineSite(
    id: 'm04',
    name: 'Mine 04',
    region: 'East Access',
    levelLabel: 'Level 180',
  ),
  MineSite(
    id: 'm11',
    name: 'Mine 11',
    region: 'Lower Drift',
    levelLabel: 'Level 320',
  ),
  MineSite(
    id: 'm02',
    name: 'Mine 02',
    region: 'West Field',
    levelLabel: 'Level 210',
  ),
  MineSite(
    id: 'm09',
    name: 'Mine 09',
    region: 'Upper Stope',
    levelLabel: 'Level 260',
  ),
  MineSite(
    id: 'm05',
    name: 'Mine 05',
    region: 'Deep Level',
    levelLabel: 'Level 380',
  ),
];

MineSite mineById(String id) {
  for (final mine in demoMines) {
    if (mine.id == id) return mine;
  }
  return demoMines.first;
}

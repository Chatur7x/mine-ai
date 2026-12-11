import 'dart:io';

import 'package:drift/drift.dart';
import 'package:drift/native.dart';
import 'package:path/path.dart' as p;
import 'package:path_provider/path_provider.dart';

part 'database.g.dart';

/// Cache of probe metadata plus each probe's *latest* status only.
///
/// High-rate raw sensor streams are intentionally never stored here; a real
/// gateway would reduce a stream to its latest status before caching.
@DataClassName('ProbeRow')
class Probes extends Table {
  TextColumn get id => text()();
  TextColumn get code => text()();
  TextColumn get name => text()();
  TextColumn get location => text()();
  TextColumn get linkLabel => text()();
  RealColumn get mapX => real()();
  RealColumn get mapY => real()();
  DateTimeColumn get updatedAt => dateTime()();

  @override
  Set<Column> get primaryKey => {id};
}

@DriftDatabase(tables: [Probes])
class AppDatabase extends _$AppDatabase {
  AppDatabase(super.executor);

  @override
  int get schemaVersion => 1;
}

/// Lazy executor so providers can construct [AppDatabase] synchronously
/// while the documents directory resolves asynchronously.
LazyDatabase appDatabaseExecutor() {
  return LazyDatabase(() async {
    final dir = await getApplicationDocumentsDirectory();
    final file = File(p.join(dir.path, 'stratawatch.sqlite'));
    return NativeDatabase(file);
  });
}

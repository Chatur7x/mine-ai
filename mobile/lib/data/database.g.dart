// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'database.dart';

// ignore_for_file: type=lint
class $ProbesTable extends Probes with TableInfo<$ProbesTable, ProbeRow> {
  @override
  final GeneratedDatabase attachedDatabase;
  final String? _alias;
  $ProbesTable(this.attachedDatabase, [this._alias]);
  static const VerificationMeta _idMeta = const VerificationMeta('id');
  @override
  late final GeneratedColumn<String> id = GeneratedColumn<String>(
    'id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _codeMeta = const VerificationMeta('code');
  @override
  late final GeneratedColumn<String> code = GeneratedColumn<String>(
    'code',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _nameMeta = const VerificationMeta('name');
  @override
  late final GeneratedColumn<String> name = GeneratedColumn<String>(
    'name',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _locationMeta = const VerificationMeta(
    'location',
  );
  @override
  late final GeneratedColumn<String> location = GeneratedColumn<String>(
    'location',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _linkLabelMeta = const VerificationMeta(
    'linkLabel',
  );
  @override
  late final GeneratedColumn<String> linkLabel = GeneratedColumn<String>(
    'link_label',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _mapXMeta = const VerificationMeta('mapX');
  @override
  late final GeneratedColumn<double> mapX = GeneratedColumn<double>(
    'map_x',
    aliasedName,
    false,
    type: DriftSqlType.double,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _mapYMeta = const VerificationMeta('mapY');
  @override
  late final GeneratedColumn<double> mapY = GeneratedColumn<double>(
    'map_y',
    aliasedName,
    false,
    type: DriftSqlType.double,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _updatedAtMeta = const VerificationMeta(
    'updatedAt',
  );
  @override
  late final GeneratedColumn<DateTime> updatedAt = GeneratedColumn<DateTime>(
    'updated_at',
    aliasedName,
    false,
    type: DriftSqlType.dateTime,
    requiredDuringInsert: true,
  );
  @override
  List<GeneratedColumn> get $columns => [
    id,
    code,
    name,
    location,
    linkLabel,
    mapX,
    mapY,
    updatedAt,
  ];
  @override
  String get aliasedName => _alias ?? actualTableName;
  @override
  String get actualTableName => $name;
  static const String $name = 'probes';
  @override
  VerificationContext validateIntegrity(
    Insertable<ProbeRow> instance, {
    bool isInserting = false,
  }) {
    final context = VerificationContext();
    final data = instance.toColumns(true);
    if (data.containsKey('id')) {
      context.handle(_idMeta, id.isAcceptableOrUnknown(data['id']!, _idMeta));
    } else if (isInserting) {
      context.missing(_idMeta);
    }
    if (data.containsKey('code')) {
      context.handle(
        _codeMeta,
        code.isAcceptableOrUnknown(data['code']!, _codeMeta),
      );
    } else if (isInserting) {
      context.missing(_codeMeta);
    }
    if (data.containsKey('name')) {
      context.handle(
        _nameMeta,
        name.isAcceptableOrUnknown(data['name']!, _nameMeta),
      );
    } else if (isInserting) {
      context.missing(_nameMeta);
    }
    if (data.containsKey('location')) {
      context.handle(
        _locationMeta,
        location.isAcceptableOrUnknown(data['location']!, _locationMeta),
      );
    } else if (isInserting) {
      context.missing(_locationMeta);
    }
    if (data.containsKey('link_label')) {
      context.handle(
        _linkLabelMeta,
        linkLabel.isAcceptableOrUnknown(data['link_label']!, _linkLabelMeta),
      );
    } else if (isInserting) {
      context.missing(_linkLabelMeta);
    }
    if (data.containsKey('map_x')) {
      context.handle(
        _mapXMeta,
        mapX.isAcceptableOrUnknown(data['map_x']!, _mapXMeta),
      );
    } else if (isInserting) {
      context.missing(_mapXMeta);
    }
    if (data.containsKey('map_y')) {
      context.handle(
        _mapYMeta,
        mapY.isAcceptableOrUnknown(data['map_y']!, _mapYMeta),
      );
    } else if (isInserting) {
      context.missing(_mapYMeta);
    }
    if (data.containsKey('updated_at')) {
      context.handle(
        _updatedAtMeta,
        updatedAt.isAcceptableOrUnknown(data['updated_at']!, _updatedAtMeta),
      );
    } else if (isInserting) {
      context.missing(_updatedAtMeta);
    }
    return context;
  }

  @override
  Set<GeneratedColumn> get $primaryKey => {id};
  @override
  ProbeRow map(Map<String, dynamic> data, {String? tablePrefix}) {
    final effectivePrefix = tablePrefix != null ? '$tablePrefix.' : '';
    return ProbeRow(
      id: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}id'],
      )!,
      code: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}code'],
      )!,
      name: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}name'],
      )!,
      location: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}location'],
      )!,
      linkLabel: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}link_label'],
      )!,
      mapX: attachedDatabase.typeMapping.read(
        DriftSqlType.double,
        data['${effectivePrefix}map_x'],
      )!,
      mapY: attachedDatabase.typeMapping.read(
        DriftSqlType.double,
        data['${effectivePrefix}map_y'],
      )!,
      updatedAt: attachedDatabase.typeMapping.read(
        DriftSqlType.dateTime,
        data['${effectivePrefix}updated_at'],
      )!,
    );
  }

  @override
  $ProbesTable createAlias(String alias) {
    return $ProbesTable(attachedDatabase, alias);
  }
}

class ProbeRow extends DataClass implements Insertable<ProbeRow> {
  final String id;
  final String code;
  final String name;
  final String location;
  final String linkLabel;
  final double mapX;
  final double mapY;
  final DateTime updatedAt;
  const ProbeRow({
    required this.id,
    required this.code,
    required this.name,
    required this.location,
    required this.linkLabel,
    required this.mapX,
    required this.mapY,
    required this.updatedAt,
  });
  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    map['id'] = Variable<String>(id);
    map['code'] = Variable<String>(code);
    map['name'] = Variable<String>(name);
    map['location'] = Variable<String>(location);
    map['link_label'] = Variable<String>(linkLabel);
    map['map_x'] = Variable<double>(mapX);
    map['map_y'] = Variable<double>(mapY);
    map['updated_at'] = Variable<DateTime>(updatedAt);
    return map;
  }

  ProbesCompanion toCompanion(bool nullToAbsent) {
    return ProbesCompanion(
      id: Value(id),
      code: Value(code),
      name: Value(name),
      location: Value(location),
      linkLabel: Value(linkLabel),
      mapX: Value(mapX),
      mapY: Value(mapY),
      updatedAt: Value(updatedAt),
    );
  }

  factory ProbeRow.fromJson(
    Map<String, dynamic> json, {
    ValueSerializer? serializer,
  }) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return ProbeRow(
      id: serializer.fromJson<String>(json['id']),
      code: serializer.fromJson<String>(json['code']),
      name: serializer.fromJson<String>(json['name']),
      location: serializer.fromJson<String>(json['location']),
      linkLabel: serializer.fromJson<String>(json['linkLabel']),
      mapX: serializer.fromJson<double>(json['mapX']),
      mapY: serializer.fromJson<double>(json['mapY']),
      updatedAt: serializer.fromJson<DateTime>(json['updatedAt']),
    );
  }
  @override
  Map<String, dynamic> toJson({ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return <String, dynamic>{
      'id': serializer.toJson<String>(id),
      'code': serializer.toJson<String>(code),
      'name': serializer.toJson<String>(name),
      'location': serializer.toJson<String>(location),
      'linkLabel': serializer.toJson<String>(linkLabel),
      'mapX': serializer.toJson<double>(mapX),
      'mapY': serializer.toJson<double>(mapY),
      'updatedAt': serializer.toJson<DateTime>(updatedAt),
    };
  }

  ProbeRow copyWith({
    String? id,
    String? code,
    String? name,
    String? location,
    String? linkLabel,
    double? mapX,
    double? mapY,
    DateTime? updatedAt,
  }) => ProbeRow(
    id: id ?? this.id,
    code: code ?? this.code,
    name: name ?? this.name,
    location: location ?? this.location,
    linkLabel: linkLabel ?? this.linkLabel,
    mapX: mapX ?? this.mapX,
    mapY: mapY ?? this.mapY,
    updatedAt: updatedAt ?? this.updatedAt,
  );
  ProbeRow copyWithCompanion(ProbesCompanion data) {
    return ProbeRow(
      id: data.id.present ? data.id.value : this.id,
      code: data.code.present ? data.code.value : this.code,
      name: data.name.present ? data.name.value : this.name,
      location: data.location.present ? data.location.value : this.location,
      linkLabel: data.linkLabel.present ? data.linkLabel.value : this.linkLabel,
      mapX: data.mapX.present ? data.mapX.value : this.mapX,
      mapY: data.mapY.present ? data.mapY.value : this.mapY,
      updatedAt: data.updatedAt.present ? data.updatedAt.value : this.updatedAt,
    );
  }

  @override
  String toString() {
    return (StringBuffer('ProbeRow(')
          ..write('id: $id, ')
          ..write('code: $code, ')
          ..write('name: $name, ')
          ..write('location: $location, ')
          ..write('linkLabel: $linkLabel, ')
          ..write('mapX: $mapX, ')
          ..write('mapY: $mapY, ')
          ..write('updatedAt: $updatedAt')
          ..write(')'))
        .toString();
  }

  @override
  int get hashCode =>
      Object.hash(id, code, name, location, linkLabel, mapX, mapY, updatedAt);
  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      (other is ProbeRow &&
          other.id == this.id &&
          other.code == this.code &&
          other.name == this.name &&
          other.location == this.location &&
          other.linkLabel == this.linkLabel &&
          other.mapX == this.mapX &&
          other.mapY == this.mapY &&
          other.updatedAt == this.updatedAt);
}

class ProbesCompanion extends UpdateCompanion<ProbeRow> {
  final Value<String> id;
  final Value<String> code;
  final Value<String> name;
  final Value<String> location;
  final Value<String> linkLabel;
  final Value<double> mapX;
  final Value<double> mapY;
  final Value<DateTime> updatedAt;
  final Value<int> rowid;
  const ProbesCompanion({
    this.id = const Value.absent(),
    this.code = const Value.absent(),
    this.name = const Value.absent(),
    this.location = const Value.absent(),
    this.linkLabel = const Value.absent(),
    this.mapX = const Value.absent(),
    this.mapY = const Value.absent(),
    this.updatedAt = const Value.absent(),
    this.rowid = const Value.absent(),
  });
  ProbesCompanion.insert({
    required String id,
    required String code,
    required String name,
    required String location,
    required String linkLabel,
    required double mapX,
    required double mapY,
    required DateTime updatedAt,
    this.rowid = const Value.absent(),
  }) : id = Value(id),
       code = Value(code),
       name = Value(name),
       location = Value(location),
       linkLabel = Value(linkLabel),
       mapX = Value(mapX),
       mapY = Value(mapY),
       updatedAt = Value(updatedAt);
  static Insertable<ProbeRow> custom({
    Expression<String>? id,
    Expression<String>? code,
    Expression<String>? name,
    Expression<String>? location,
    Expression<String>? linkLabel,
    Expression<double>? mapX,
    Expression<double>? mapY,
    Expression<DateTime>? updatedAt,
    Expression<int>? rowid,
  }) {
    return RawValuesInsertable({
      if (id != null) 'id': id,
      if (code != null) 'code': code,
      if (name != null) 'name': name,
      if (location != null) 'location': location,
      if (linkLabel != null) 'link_label': linkLabel,
      if (mapX != null) 'map_x': mapX,
      if (mapY != null) 'map_y': mapY,
      if (updatedAt != null) 'updated_at': updatedAt,
      if (rowid != null) 'rowid': rowid,
    });
  }

  ProbesCompanion copyWith({
    Value<String>? id,
    Value<String>? code,
    Value<String>? name,
    Value<String>? location,
    Value<String>? linkLabel,
    Value<double>? mapX,
    Value<double>? mapY,
    Value<DateTime>? updatedAt,
    Value<int>? rowid,
  }) {
    return ProbesCompanion(
      id: id ?? this.id,
      code: code ?? this.code,
      name: name ?? this.name,
      location: location ?? this.location,
      linkLabel: linkLabel ?? this.linkLabel,
      mapX: mapX ?? this.mapX,
      mapY: mapY ?? this.mapY,
      updatedAt: updatedAt ?? this.updatedAt,
      rowid: rowid ?? this.rowid,
    );
  }

  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    if (id.present) {
      map['id'] = Variable<String>(id.value);
    }
    if (code.present) {
      map['code'] = Variable<String>(code.value);
    }
    if (name.present) {
      map['name'] = Variable<String>(name.value);
    }
    if (location.present) {
      map['location'] = Variable<String>(location.value);
    }
    if (linkLabel.present) {
      map['link_label'] = Variable<String>(linkLabel.value);
    }
    if (mapX.present) {
      map['map_x'] = Variable<double>(mapX.value);
    }
    if (mapY.present) {
      map['map_y'] = Variable<double>(mapY.value);
    }
    if (updatedAt.present) {
      map['updated_at'] = Variable<DateTime>(updatedAt.value);
    }
    if (rowid.present) {
      map['rowid'] = Variable<int>(rowid.value);
    }
    return map;
  }

  @override
  String toString() {
    return (StringBuffer('ProbesCompanion(')
          ..write('id: $id, ')
          ..write('code: $code, ')
          ..write('name: $name, ')
          ..write('location: $location, ')
          ..write('linkLabel: $linkLabel, ')
          ..write('mapX: $mapX, ')
          ..write('mapY: $mapY, ')
          ..write('updatedAt: $updatedAt, ')
          ..write('rowid: $rowid')
          ..write(')'))
        .toString();
  }
}

abstract class _$AppDatabase extends GeneratedDatabase {
  _$AppDatabase(QueryExecutor e) : super(e);
  $AppDatabaseManager get managers => $AppDatabaseManager(this);
  late final $ProbesTable probes = $ProbesTable(this);
  @override
  Iterable<TableInfo<Table, Object?>> get allTables =>
      allSchemaEntities.whereType<TableInfo<Table, Object?>>();
  @override
  List<DatabaseSchemaEntity> get allSchemaEntities => [probes];
}

typedef $$ProbesTableCreateCompanionBuilder = ProbesCompanion Function({
  required String id,
  required String code,
  required String name,
  required String location,
  required String linkLabel,
  required double mapX,
  required double mapY,
  required DateTime updatedAt,
  Value<int> rowid,
});
typedef $$ProbesTableUpdateCompanionBuilder = ProbesCompanion Function({
  Value<String> id,
  Value<String> code,
  Value<String> name,
  Value<String> location,
  Value<String> linkLabel,
  Value<double> mapX,
  Value<double> mapY,
  Value<DateTime> updatedAt,
  Value<int> rowid,
});

class $$ProbesTableFilterComposer
    extends Composer<_$AppDatabase, $ProbesTable> {
  $$ProbesTableFilterComposer({
    required super.$db,
    required super.$table,
    super.joinBuilder,
    super.$addJoinBuilderToRootComposer,
    super.$removeJoinBuilderFromRootComposer,
  });
  ColumnFilters<String> get id => $composableBuilder(
    column: $table.id,
    builder: (column) => ColumnFilters(column),
  );

  ColumnFilters<String> get code => $composableBuilder(
    column: $table.code,
    builder: (column) => ColumnFilters(column),
  );

  ColumnFilters<String> get name => $composableBuilder(
    column: $table.name,
    builder: (column) => ColumnFilters(column),
  );

  ColumnFilters<String> get location => $composableBuilder(
    column: $table.location,
    builder: (column) => ColumnFilters(column),
  );

  ColumnFilters<String> get linkLabel => $composableBuilder(
    column: $table.linkLabel,
    builder: (column) => ColumnFilters(column),
  );

  ColumnFilters<double> get mapX => $composableBuilder(
    column: $table.mapX,
    builder: (column) => ColumnFilters(column),
  );

  ColumnFilters<double> get mapY => $composableBuilder(
    column: $table.mapY,
    builder: (column) => ColumnFilters(column),
  );

  ColumnFilters<DateTime> get updatedAt => $composableBuilder(
    column: $table.updatedAt,
    builder: (column) => ColumnFilters(column),
  );
}

class $$ProbesTableOrderingComposer
    extends Composer<_$AppDatabase, $ProbesTable> {
  $$ProbesTableOrderingComposer({
    required super.$db,
    required super.$table,
    super.joinBuilder,
    super.$addJoinBuilderToRootComposer,
    super.$removeJoinBuilderFromRootComposer,
  });
  ColumnOrderings<String> get id => $composableBuilder(
    column: $table.id,
    builder: (column) => ColumnOrderings(column),
  );

  ColumnOrderings<String> get code => $composableBuilder(
    column: $table.code,
    builder: (column) => ColumnOrderings(column),
  );

  ColumnOrderings<String> get name => $composableBuilder(
    column: $table.name,
    builder: (column) => ColumnOrderings(column),
  );

  ColumnOrderings<String> get location => $composableBuilder(
    column: $table.location,
    builder: (column) => ColumnOrderings(column),
  );

  ColumnOrderings<String> get linkLabel => $composableBuilder(
    column: $table.linkLabel,
    builder: (column) => ColumnOrderings(column),
  );

  ColumnOrderings<double> get mapX => $composableBuilder(
    column: $table.mapX,
    builder: (column) => ColumnOrderings(column),
  );

  ColumnOrderings<double> get mapY => $composableBuilder(
    column: $table.mapY,
    builder: (column) => ColumnOrderings(column),
  );

  ColumnOrderings<DateTime> get updatedAt => $composableBuilder(
    column: $table.updatedAt,
    builder: (column) => ColumnOrderings(column),
  );
}

class $$ProbesTableAnnotationComposer
    extends Composer<_$AppDatabase, $ProbesTable> {
  $$ProbesTableAnnotationComposer({
    required super.$db,
    required super.$table,
    super.joinBuilder,
    super.$addJoinBuilderToRootComposer,
    super.$removeJoinBuilderFromRootComposer,
  });
  GeneratedColumn<String> get id =>
      $composableBuilder(column: $table.id, builder: (column) => column);

  GeneratedColumn<String> get code =>
      $composableBuilder(column: $table.code, builder: (column) => column);

  GeneratedColumn<String> get name =>
      $composableBuilder(column: $table.name, builder: (column) => column);

  GeneratedColumn<String> get location =>
      $composableBuilder(column: $table.location, builder: (column) => column);

  GeneratedColumn<String> get linkLabel =>
      $composableBuilder(column: $table.linkLabel, builder: (column) => column);

  GeneratedColumn<double> get mapX =>
      $composableBuilder(column: $table.mapX, builder: (column) => column);

  GeneratedColumn<double> get mapY =>
      $composableBuilder(column: $table.mapY, builder: (column) => column);

  GeneratedColumn<DateTime> get updatedAt =>
      $composableBuilder(column: $table.updatedAt, builder: (column) => column);
}

class $$ProbesTableTableManager
    extends
        RootTableManager<
          _$AppDatabase,
          $ProbesTable,
          ProbeRow,
          $$ProbesTableFilterComposer,
          $$ProbesTableOrderingComposer,
          $$ProbesTableAnnotationComposer,
          $$ProbesTableCreateCompanionBuilder,
          $$ProbesTableUpdateCompanionBuilder,
          (ProbeRow, BaseReferences<_$AppDatabase, $ProbesTable, ProbeRow>),
          ProbeRow,
          PrefetchHooks Function()
        > {
  $$ProbesTableTableManager(_$AppDatabase db, $ProbesTable table)
    : super(
        TableManagerState(
          db: db,
          table: table,
          createFilteringComposer: () =>
              $$ProbesTableFilterComposer($db: db, $table: table),
          createOrderingComposer: () =>
              $$ProbesTableOrderingComposer($db: db, $table: table),
          createComputedFieldComposer: () =>
              $$ProbesTableAnnotationComposer($db: db, $table: table),
          updateCompanionCallback:
              ({
                Value<String> id = const Value.absent(),
                Value<String> code = const Value.absent(),
                Value<String> name = const Value.absent(),
                Value<String> location = const Value.absent(),
                Value<String> linkLabel = const Value.absent(),
                Value<double> mapX = const Value.absent(),
                Value<double> mapY = const Value.absent(),
                Value<DateTime> updatedAt = const Value.absent(),
                Value<int> rowid = const Value.absent(),
              }) => ProbesCompanion(
                id: id,
                code: code,
                name: name,
                location: location,
                linkLabel: linkLabel,
                mapX: mapX,
                mapY: mapY,
                updatedAt: updatedAt,
                rowid: rowid,
              ),
          createCompanionCallback:
              ({
                required String id,
                required String code,
                required String name,
                required String location,
                required String linkLabel,
                required double mapX,
                required double mapY,
                required DateTime updatedAt,
                Value<int> rowid = const Value.absent(),
              }) => ProbesCompanion.insert(
                id: id,
                code: code,
                name: name,
                location: location,
                linkLabel: linkLabel,
                mapX: mapX,
                mapY: mapY,
                updatedAt: updatedAt,
                rowid: rowid,
              ),
          withReferenceMapper: (p0) => p0
              .map(
                (e) => (
                  e.readTable<$ProbesTable, ProbeRow>(table),
                  BaseReferences<_$AppDatabase, $ProbesTable, ProbeRow>(
                    db,
                    table,
                    e,
                  ),
                ),
              )
              .toList(),
          prefetchHooksCallback: null,
        ),
      );
}

typedef $$ProbesTableProcessedTableManager =
    ProcessedTableManager<
      _$AppDatabase,
      $ProbesTable,
      ProbeRow,
      $$ProbesTableFilterComposer,
      $$ProbesTableOrderingComposer,
      $$ProbesTableAnnotationComposer,
      $$ProbesTableCreateCompanionBuilder,
      $$ProbesTableUpdateCompanionBuilder,
      (ProbeRow, BaseReferences<_$AppDatabase, $ProbesTable, ProbeRow>),
      ProbeRow,
      PrefetchHooks Function()
    >;

class $AppDatabaseManager {
  final _$AppDatabase _db;
  $AppDatabaseManager(this._db);
  $$ProbesTableTableManager get probes =>
      $$ProbesTableTableManager(_db, _db.probes);
}

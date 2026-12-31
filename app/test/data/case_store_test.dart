import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';

import 'package:arogyaone/data/case_store.dart';
import 'package:arogyaone/data/models.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';

/// Every call fails, like a browser page that is not a secure context.
class BrokenKeys extends Fake implements FlutterSecureStorage {}

const name = 'Testpatient Madeupname';

CaseFile caseFile({
  String id = '11111111-1111-4111-8111-111111111111',
  String title = 'Held over a bill',
  String createdAt = '2026-12-31T10:00:00+05:30',
}) => CaseFile.fromJson({
  'schema': 1,
  'case_id': id,
  'title': title,
  'created_at': createdAt,
  'facts': {'patient_name': name, 'hospital_name': 'Sample Hospital'},
  'claims': <dynamic>[],
  'plan': <dynamic>[],
  'desk_cards': <dynamic>[],
  'ladder': <dynamic>[],
  'drafts': <dynamic>[],
  'timers': <dynamic>[],
  'timeline': <dynamic>[],
  'messages': [
    {'at': createdAt, 'role': 'user', 'text': 'मेरे पिता को रोक रखा है'},
  ],
  'agent_steps': <dynamic>[],
  'added_later': {'kept': true},
});

String json(CaseFile? file) => jsonEncode(file?.toJson());

void main() {
  late Directory dir;
  CaseStore? store;

  setUp(() async {
    FlutterSecureStorage.setMockInitialValues({});
    dir = await Directory.systemTemp.createTemp('case_store_test');
  });

  tearDown(() async {
    await store?.close();
    store = null;
    await dir.delete(recursive: true);
  });

  Future<CaseStore> open({FlutterSecureStorage? keys}) async {
    await store?.close();
    return store = await CaseStore.open(
      path: dir.path,
      keys: keys ?? const FlutterSecureStorage(),
    );
  }

  Iterable<File> files() => dir.listSync().whereType<File>();

  bool onDisk(List<int> bytes) => files()
      .where((f) => !f.path.endsWith('.lock'))
      .any(
        (f) =>
            latin1.decode(f.readAsBytesSync()).contains(latin1.decode(bytes)),
      );

  test('a new store is empty and has no problem', () async {
    final s = await open();
    expect(s.current(), isNull);
    expect(s.list(), isEmpty);
    expect(s.problem, isNull);
  });

  test('save, close, reopen gives the same case', () async {
    await (await open()).save(caseFile());
    final s = await open();
    expect(json(s.current()), json(caseFile()));
    expect(s.problem, isNull);
  });

  test('lists cases newest first; the last saved one is current', () async {
    final older = caseFile();
    final newer = caseFile(
      id: '22222222-2222-4222-8222-222222222222',
      title: 'Records refused',
      createdAt: '2026-12-31T12:00:00+05:30',
    );
    var s = await open();
    await s.save(newer);
    await s.save(older);
    s = await open();
    expect(s.list().map((c) => c.title), [
      'Records refused',
      'Held over a bill',
    ]);
    expect(s.list().first.caseId, newer.toJson()['case_id']);
    expect(
      s.list().first.createdAt,
      DateTime.parse('2026-12-31T12:00:00+05:30'),
    );
    expect(json(s.current()), json(older));
  });

  test('the files on disk do not contain names or photos', () async {
    final s = await open();
    await s.save(caseFile());
    await s.setSetting('user_name', name);
    await s.savePhoto(Uint8List.fromList(utf8.encode('made-up photo bytes')));
    await s.close();
    // Box keys are not encrypted, so this shows that the search finds things.
    expect(onDisk(utf8.encode('setting:user_name')), isTrue);
    expect(onDisk(utf8.encode(name)), isFalse);
    expect(onDisk(utf8.encode('made-up photo bytes')), isFalse);
  });

  for (final (what, keys) in [
    ('a lost key', <String, String>{}),
    ('a damaged key', {CaseStore.keyName: 'not a key!'}),
  ]) {
    test('$what starts empty, says so, and can save again', () async {
      var s = await open();
      await s.save(caseFile());
      await s.savePhoto(Uint8List.fromList([1, 2, 3]));
      await s.close();
      FlutterSecureStorage.setMockInitialValues(keys);

      s = await open();
      expect(s.problem, StoreProblem.unreadable);
      expect(s.current(), isNull);
      expect(s.list(), isEmpty);

      await s.save(caseFile(title: 'Again'));
      s = await open();
      expect(s.problem, isNull);
      expect(s.list().single.title, 'Again');
    });
  }

  test('a damaged box starts empty and says so', () async {
    await (await open()).save(caseFile());
    await store!.close();
    for (final file in files().where((f) => f.path.endsWith('.hive'))) {
      // A frame that claims to be 16 bytes long and is nonsense.
      file.writeAsBytesSync([16, 0, 0, 0, ...List.filled(60, 7)]);
    }
    final s = await open();
    expect(s.problem, StoreProblem.unreadable);
    expect(s.current(), isNull);
    await s.save(caseFile());
    expect(json((await open()).current()), json(caseFile()));
  });

  test('damaged photos alone leave the case', () async {
    var s = await open();
    await s.save(caseFile());
    final id = await s.savePhoto(Uint8List.fromList([1, 2, 3]));
    await s.close();
    File('${dir.path}/photos.hive')
        .writeAsBytesSync([16, 0, 0, 0, ...List.filled(60, 7)]);

    s = await open();
    expect(s.problem, StoreProblem.unreadable);
    expect(json(s.current()), json(caseFile()));
    expect(await s.photo(id), isNull);
    final again = await s.savePhoto(Uint8List.fromList([4]));
    expect(await (await open()).photo(again), [4]);
  });

  for (final box in ['cases', 'photos']) {
    test('an I/O failure opening $box leaves the files in place', () async {
      var s = await open();
      await s.save(caseFile());
      final id = await s.savePhoto(Uint8List.fromList([1, 2, 3]));
      await s.close();
      List<int> bytes(String name) =>
          File('${dir.path}/$name.hive').readAsBytesSync();
      final before = [bytes('cases'), bytes('photos')];

      // A directory where the lock file goes makes the open fail.
      final lock = File('${dir.path}/$box.lock');
      if (lock.existsSync()) lock.deleteSync();
      final blocker = Directory(lock.path)..createSync();

      s = await open();
      expect(s.problem, StoreProblem.unavailable);
      expect([bytes('cases'), bytes('photos')], before);

      await s.close();
      blocker.deleteSync();
      s = await open();
      expect(s.problem, isNull);
      expect(json(s.current()), json(caseFile()));
      expect(await s.photo(id), [1, 2, 3]);
    });
  }

  test('without key storage it works in memory and leaves the files', () async {
    await (await open()).save(caseFile());

    var s = await open(keys: BrokenKeys());
    expect(s.problem, StoreProblem.unavailable);
    expect(s.current(), isNull);
    await s.save(caseFile(title: 'In memory'));
    expect(s.list().single.title, 'In memory');
    final id = await s.savePhoto(Uint8List.fromList([1, 2, 3]));
    expect(await s.photo(id), [1, 2, 3]);
    await s.setSetting('consent', true);
    expect(s.getSetting('consent'), true);

    // The saved files could not be removed, so clear must not look done.
    await expectLater(s.clear(), throwsA(isA<StoreUnavailable>()));
    expect(s.current(), isNull);

    s = await open();
    expect(s.problem, isNull);
    expect(json(s.current()), json(caseFile()));
  });

  test('photos are kept; over 10 MB is refused', () async {
    var s = await open();
    final photo = Uint8List(CaseStore.maxPhotoBytes)..[0] = 9;
    final id = await s.savePhoto(photo);
    await expectLater(
      s.savePhoto(Uint8List(CaseStore.maxPhotoBytes + 1)),
      throwsA(isA<PhotoTooLarge>()),
    );
    s = await open();
    expect(await s.photo(id), photo);
    expect(await s.photo('no-such-photo'), isNull);
  });

  test('settings are kept, and null removes one', () async {
    var s = await open();
    await s.setSetting('language', 'hi');
    await s.setSetting('consent', true);
    s = await open();
    expect(s.getSetting('language'), 'hi');
    expect(s.getSetting('consent'), true);
    await s.setSetting('language', null);
    expect((await open()).getSetting('language'), isNull);
  });

  test('clear removes cases, photos and settings for good', () async {
    var s = await open();
    await s.save(caseFile());
    final id = await s.savePhoto(Uint8List.fromList([1, 2, 3]));
    await s.setSetting('consent', true);
    await s.clear();
    expect(s.current(), isNull);
    s = await open();
    expect(s.problem, isNull);
    expect(s.current(), isNull);
    expect(s.list(), isEmpty);
    expect(await s.photo(id), isNull);
    expect(s.getSetting('consent'), isNull);
  });
}

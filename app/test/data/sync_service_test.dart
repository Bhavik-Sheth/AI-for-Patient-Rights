import 'dart:io';
import 'dart:typed_data';

import 'package:arogyaone/data/auth_service.dart';
import 'package:arogyaone/data/case_controller.dart';
import 'package:arogyaone/data/case_store.dart';
import 'package:arogyaone/data/fake_agent_api.dart';
import 'package:arogyaone/data/models.dart';
import 'package:arogyaone/features/account/account.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';

import 'fake_server.dart';

final photoBytes = Uint8List.fromList([0xFF, 0xD8, 0xFF, 1, 2, 3]);

CaseFile guestCase({String? photoId, String note = 'सैंपल नोट'}) => CaseFile(
  caseId: '11111111-1111-4111-8111-111111111111',
  createdAt: DateTime.utc(2026, 12, 31, 10),
  title: 'Held over a bill',
  facts: Facts.fromJson(const {'hospital_name': 'Sample Hospital'}),
  timeline: [
    TimelineEvent(
      id: 'e1',
      at: DateTime.utc(2026, 12, 31, 11),
      type: photoId == null ? 'note' : 'photo',
      text: note,
      photoId: photoId,
    ),
  ],
  extra: const {
    'added_later': {'kept': true},
  },
);

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  late Directory dir;
  late CaseStore store;
  late CaseController cases;
  late FakeServer server;
  late FakeAuthService auth;
  late Account account;

  setUp(() async {
    FlutterSecureStorage.setMockInitialValues({});
    dir = await Directory.systemTemp.createTemp('sync_service_test');
    store = await CaseStore.open(path: dir.path);
    cases = CaseController(FakeAgentApi(), store);
    server = FakeServer();
    auth = FakeAuthService();
    account = Account(
      auth,
      cases,
      baseUrl: FakeServer.url,
      client: server.client,
      settle: const Duration(milliseconds: 5),
      retryAfter: const Duration(milliseconds: 20),
    );
  });

  tearDown(() async {
    account.dispose();
    await account.idle;
    cases.dispose();
    await store.close();
    await dir.delete(recursive: true);
  });

  /// Lets the token arrive and the work it starts finish.
  Future<void> synced() async {
    await pumpEventQueue();
    await account.idle;
  }

  Future<void> later() async {
    await Future<void>.delayed(const Duration(milliseconds: 100));
    await synced();
  }

  Future<void> signIn() async {
    await account.signIn();
    await synced();
  }

  /// A guest case with one photo, already on the device.
  Future<String> saveGuestCase() async {
    final photoId = await store.savePhoto(photoBytes);
    cases.put(guestCase(photoId: photoId), open: true);
    return photoId;
  }

  test('sign-in pushes the guest case with the same ID, all of it', () async {
    final photoId = await saveGuestCase();
    final before = cases.file;

    await signIn();

    final id = before.caseId;
    expect(server.cases.keys, [id]);
    expect(cases.file.caseId, id);
    final saved = CaseFile.fromJson(server.cases[id]!);
    expect(saved.toJson(), cases.file.toJson());
    expect(saved.extra, before.extra);
    expect(saved.facts.hospitalName, 'Sample Hospital');
    final event = saved.timeline.single;
    expect(event.text, 'सैंपल नोट');
    expect(event.photoId, photoId);
    expect(server.confirmed, {event.attachmentId});
    expect(server.uploads[event.attachmentId], photoBytes);
    expect(account.failed, isFalse);
    expect(account.unsaved, isFalse);
  });

  test('a later change is pushed on its own', () async {
    await saveGuestCase();
    await signIn();

    cases.addEvent(
      TimelineEvent(id: 'e2', at: DateTime.utc(2026), type: 'note'),
    );
    await later();

    expect(server.cases[cases.file.caseId]!['timeline'], hasLength(2));
    expect(account.unsaved, isFalse);
  });

  test('a failed push keeps the local case and retries later', () async {
    await saveGuestCase();
    server.offline = true;

    await signIn();
    expect(account.failed, isTrue);
    expect(account.unsaved, isTrue);
    expect(store.current()!.title, 'Held over a bill');

    server.offline = false;
    await later();
    expect(server.cases, hasLength(1));
    expect(account.failed, isFalse);
    expect(account.unsaved, isFalse);
  });

  test('a photo that fails to upload stays local', () async {
    final photoId = await saveGuestCase();
    server.refuseUploads = true;

    await signIn();
    expect(server.cases, hasLength(1));
    expect(server.confirmed, isEmpty);
    expect(cases.file.timeline.single.attachmentId, isNull);
    expect(await store.photo(photoId), photoBytes);
    expect(account.unsaved, isTrue);

    server.refuseUploads = false;
    await later();
    expect(server.confirmed, hasLength(1));
    expect(account.unsaved, isFalse);
  });

  for (final step in ['PUT', 'confirm']) {
    test('repeated $step failures leave no attachment rows behind', () async {
      await saveGuestCase();
      server
        ..refuseUploads = step == 'PUT'
        ..refuseConfirm = step == 'confirm';

      await signIn();
      await later();
      // Stops the retries, so none is half way through.
      await account.signOut(removeCopy: false);

      expect(server.created, greaterThan(1));
      expect(server.rows, isEmpty);
    });
  }

  test('a row that cannot be deleted is deleted before trying again', () async {
    await saveGuestCase();
    server
      ..refuseUploads = true
      ..refuseDelete = true;

    await signIn();
    await later();
    expect(server.created, 1);

    server
      ..refuseUploads = false
      ..refuseDelete = false;
    await later();
    expect(server.rows, server.confirmed);
    expect(server.rows, hasLength(1));
    expect(cases.file.timeline.single.attachmentId, server.rows.single);
  });

  test('a file the server does not take is left on the device', () async {
    final photoId = await store.savePhoto(Uint8List.fromList([1, 2, 3]));
    cases.put(guestCase(photoId: photoId), open: true);

    await signIn();

    expect(server.uploads, isEmpty);
    expect(account.failed, isFalse);
    expect(account.unsaved, isTrue);
  });

  group('409', () {
    Future<void> conflict() async {
      cases.put(guestCase(note: 'written here'), open: true);
      server.seed(guestCase(note: 'written elsewhere').toJson(), version: 3);
      await signIn();
    }

    String serverNote() =>
        CaseFile.fromJson(server.cases.values.single).timeline.single.text;

    test('asks which copy to keep and overwrites neither', () async {
      await conflict();
      expect(account.conflicts, hasLength(1));
      await later();
      expect(serverNote(), 'written elsewhere');
      expect(cases.file.timeline.single.text, 'written here');
      expect(server.versions.values.single, 3);
    });

    test('keeping this device\'s copy replaces the account\'s', () async {
      await conflict();
      await account.keepLocal(account.conflicts.single);
      expect(serverNote(), 'written here');
      expect(account.conflicts, isEmpty);
      expect(account.unsaved, isFalse);
    });

    test('keeping the account\'s copy replaces this device\'s', () async {
      await conflict();
      await account.keepSaved(account.conflicts.single);
      expect(cases.file.timeline.single.text, 'written elsewhere');
      expect(store.current()!.timeline.single.text, 'written elsewhere');
      expect(serverNote(), 'written elsewhere');
      expect(account.conflicts, isEmpty);
      expect(account.unsaved, isFalse);
    });

    test('is not asked when both copies are the same', () async {
      // As when the answer to an earlier push was lost.
      cases.put(guestCase(), open: true);
      server.seed(guestCase().toJson());
      await signIn();
      expect(account.conflicts, isEmpty);
      expect(account.unsaved, isFalse);
    });
  });

  test('a new device gets the saved case and opens it', () async {
    server.seed(guestCase().toJson());

    await signIn();

    expect(cases.file.caseId, guestCase().caseId);
    expect(store.current()!.title, 'Held over a bill');
    expect(account.unsaved, isFalse);
  });

  test('a newer saved copy is taken when nothing changed here', () async {
    cases.put(guestCase(), open: true);
    await signIn();
    await account.signOut(removeCopy: false);
    await synced();

    server.seed(guestCase(note: 'newer').toJson(), version: 2);
    await signIn();

    expect(account.conflicts, isEmpty);
    expect(cases.file.timeline.single.text, 'newer');
  });

  test('a newer saved copy is not taken over unsent changes', () async {
    cases.put(guestCase(), open: true);
    await signIn();
    await account.signOut(removeCopy: false);
    await synced();

    cases.put(guestCase(note: 'changed here'), open: true);
    server.seed(guestCase(note: 'newer').toJson(), version: 2);
    await signIn();

    expect(account.conflicts, hasLength(1));
    expect(cases.file.timeline.single.text, 'changed here');
  });

  test('signing out can keep the local copy or remove it', () async {
    final photoId = await saveGuestCase();
    await signIn();

    expect(await account.signOut(removeCopy: false), isTrue);
    await synced();
    expect(account.signedIn, isFalse);
    expect(store.current()!.title, 'Held over a bill');

    await signIn();
    expect(await account.signOut(removeCopy: true), isTrue);
    await synced();
    expect(store.current(), isNull);
    expect(store.list(), isEmpty);
    expect(await store.photo(photoId), isNull);
    expect(server.cases, hasLength(1));
  });

  test('without Supabase settings sign-in is not set up', () async {
    final service = await createAuthService();
    expect(service.isSetUp, isFalse);
    expect(await service.token.first, isNull);
  });
}

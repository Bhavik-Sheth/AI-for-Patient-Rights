/// Keeps the cases on this device and the ones on the account alike, using the
/// case-file calls of the API contract and the attachment routes for photos.
///
/// Nothing is overwritten unless one side has no change of its own; otherwise
/// the case becomes a [SyncConflict] for the user to settle.
library;

import 'dart:convert';
import 'dart:typed_data';

import 'package:http/http.dart' as http;

import 'case_controller.dart';
import 'models.dart';

class SyncFailure implements Exception {
  const SyncFailure([this.status]);

  /// The HTTP status, or null if the server was not reached.
  final int? status;

  @override
  String toString() => 'SyncFailure($status)';
}

/// The account's copy of a case, which differs from this device's.
class SyncConflict {
  const SyncConflict(this.saved, this.version);

  final CaseFile saved;
  final int version;
}

/// What the account is known to hold of a case.
typedef _Record = ({int version, String pushed});

class SyncService {
  SyncService(
    this.cases, {
    required this.baseUrl,
    http.Client? client,
    this.timeout = const Duration(seconds: 30),
  }) : _client = client ?? http.Client();

  final CaseController cases;
  final String baseUrl;
  final Duration timeout;
  final http.Client _client;

  /// Set while signed in.
  String? token;

  final _conflicts = <String, SyncConflict>{};

  List<SyncConflict> get conflicts => _conflicts.values.toList();

  /// Something on this device is not on the account.
  bool get unsaved => cases.store.list().any((summary) {
    final file = cases.load(summary.caseId);
    return file != null &&
        (_record(file.caseId)?.pushed != _encode(file) ||
            _photosToSend(file).isNotEmpty);
  });

  void forgetConflicts() => _conflicts.clear();

  /// Sends what changed here, then the photos. Throws the first failure, after
  /// trying every case.
  Future<void> push() => _each([
    for (final summary in cases.store.list()) summary.caseId,
  ], _pushCase);

  /// Takes what changed on the account.
  Future<void> pull() async {
    final list = await _send('GET', '/case-files');
    final newer = <String>[
      for (final item in list['case_files'] as List)
        if ((item['version'] as int) >
            (_record(item['case_id'] as String)?.version ?? 0))
          item['case_id'] as String,
    ];
    await _each(newer, _pullCase);
    // A device with nothing of its own shows what the account has.
    final summaries = cases.store.list();
    if (cases.store.current() == null && summaries.isNotEmpty && !cases.busy) {
      cases.put(cases.load(summaries.first.caseId)!, open: true);
    }
  }

  /// This device's copy replaces the account's.
  Future<void> keepLocal(SyncConflict conflict) async {
    final id = conflict.saved.caseId;
    _conflicts.remove(id);
    await _remember(id, conflict.version, '');
    await _pushCase(id);
  }

  /// The account's copy replaces this device's.
  Future<void> keepSaved(SyncConflict conflict) async {
    _conflicts.remove(conflict.saved.caseId);
    await _take(conflict);
  }

  Future<void> _each(
    List<String> ids,
    Future<void> Function(String) work,
  ) async {
    (Object, StackTrace)? failed;
    for (final id in ids) {
      if (_conflicts.containsKey(id)) continue;
      try {
        await work(id);
      } catch (e, stack) {
        failed ??= (e, stack);
      }
    }
    if (failed != null) Error.throwWithStackTrace(failed.$1, failed.$2);
  }

  Future<void> _pushCase(String id) async {
    await _putCase(id);
    if (_conflicts.containsKey(id)) return;

    final file = cases.load(id);
    if (file == null) return;
    Object? failed;
    var sent = false;
    for (final photoId in _photosToSend(file)) {
      try {
        sent = await _sendPhoto(id, photoId) || sent;
      } catch (e) {
        failed ??= e;
      }
    }
    // The case now says where its photos are.
    if (sent) await _putCase(id);
    if (failed != null) throw failed;
  }

  Future<void> _putCase(String id) async {
    final file = cases.load(id);
    if (file == null) return;
    final record = _record(id);
    final encoded = _encode(file);
    if (record?.pushed == encoded) return;

    try {
      final result = await _send('PUT', '/case-files/$id', {
        'base_version': record?.version ?? 0,
        'case': file.toJson(),
      });
      await _remember(id, result['version'] as int, encoded);
    } on SyncFailure catch (e) {
      if (e.status != 409) rethrow;
      final saved = await _get(id);
      // The same on both sides, as when the answer to a push was lost.
      if (_same(saved.saved.toJson(), file.toJson())) {
        await _remember(id, saved.version, encoded);
      } else {
        _conflicts[id] = saved;
      }
    }
  }

  Future<void> _pullCase(String id) async {
    final saved = await _get(id);
    // Read after the wait, so a change made meanwhile is seen.
    final local = cases.load(id);
    // A running turn is still writing to the open case; take it next time.
    if (cases.busy && id == cases.file.caseId) return;

    if (local == null) {
      await _take(saved);
    } else if (_same(saved.saved.toJson(), local.toJson())) {
      await _remember(id, saved.version, _encode(local));
    } else if (_record(id)?.pushed == _encode(local)) {
      await _take(saved);
    } else {
      _conflicts[id] = saved;
    }
  }

  Future<void> _take(SyncConflict saved) async {
    final file = saved.saved;
    cases.put(file, open: file.caseId == cases.file.caseId);
    await _remember(file.caseId, saved.version, _encode(file));
  }

  Future<SyncConflict> _get(String id) async {
    final result = await _send('GET', '/case-files/$id');
    return SyncConflict(
      CaseFile.fromJson(result['case'] as Json),
      result['version'] as int,
    );
  }

  /// The photos of [file] that are not on the account yet.
  List<String> _photosToSend(CaseFile file) => [
    for (final event in file.timeline)
      if (event.photoId != null && event.attachmentId == null) event.photoId!,
  ];

  /// False if there is nothing the server would take.
  Future<bool> _sendPhoto(String caseId, String photoId) async {
    final bytes = await cases.photo(photoId);
    final type = bytes == null ? null : _fileType(bytes);
    if (bytes == null || type == null) return false;

    final path = '/cases/$caseId/attachments';
    // Each upload-url call makes a row that counts towards the case's size
    // limit, so what an earlier attempt left is deleted first.
    final pending = 'attachment:$photoId';
    await _deletePending(path, pending);
    final upload = await _send('POST', '$path/upload-url', {
      'original_filename': '$photoId.${type.split('/').last}',
      'file_type': type,
      'file_size_bytes': bytes.length,
    });
    final attachmentId = upload['attachment_id'] as String;
    await cases.store.setSetting(pending, attachmentId);
    try {
      // A signed address of the file storage: the sign-in token stays out of it.
      final stored = await _client
          .put(
            Uri.parse(upload['upload_url'] as String),
            headers: {'Content-Type': type},
            body: bytes,
          )
          .timeout(timeout);
      if (stored.statusCode >= 300) throw SyncFailure(stored.statusCode);
      await _send('POST', '$path/confirm', {
        'attachment_id': attachmentId,
        'file_size_bytes': bytes.length,
      });
    } catch (_) {
      try {
        await _deletePending(path, pending);
      } catch (_) {
        // It stays pending, and is deleted before the next attempt.
      }
      rethrow;
    }

    final file = cases.load(caseId);
    if (file == null) return false;
    cases.put(
      file.copyWith(
        timeline: [
          for (final event in file.timeline)
            event.photoId == photoId
                ? TimelineEvent.fromJson({
                    ...event.toJson(),
                    'attachment_id': attachmentId,
                  })
                : event,
        ],
      ),
    );
    await cases.store.setSetting(pending, null);
    return true;
  }

  /// Deletes the attachment remembered under [key], if there is one.
  Future<void> _deletePending(String path, String key) async {
    final id = cases.store.getSetting(key) as String?;
    if (id == null) return;
    final response = await _request('DELETE', '$path/$id');
    // 404: it is gone already.
    if (response.statusCode != 204 && response.statusCode != 404) {
      throw SyncFailure(response.statusCode);
    }
    await cases.store.setSetting(key, null);
  }

  Future<Json> _send(String method, String path, [Json? body]) async {
    final response = await _request(method, path, body);
    if (response.statusCode != 200) throw SyncFailure(response.statusCode);
    return jsonDecode(utf8.decode(response.bodyBytes)) as Json;
  }

  Future<http.Response> _request(
    String method,
    String path, [
    Json? body,
  ]) async {
    final request = http.Request(method, Uri.parse('$baseUrl$path'))
      ..headers['Authorization'] = 'Bearer $token';
    if (body != null) {
      request.headers['Content-Type'] = 'application/json';
      request.body = jsonEncode(body);
    }
    try {
      return await http.Response.fromStream(
        await _client.send(request).timeout(timeout),
      ).timeout(timeout);
    } on Exception {
      throw const SyncFailure();
    }
  }

  String _key(String id) => 'sync:$id';

  _Record? _record(String id) {
    final text = cases.store.getSetting(_key(id)) as String?;
    if (text == null) return null;
    final json = jsonDecode(text) as Json;
    return (version: json['version'] as int, pushed: json['pushed'] as String);
  }

  Future<void> _remember(String id, int version, String pushed) => cases.store
      .setSetting(_key(id), jsonEncode({'version': version, 'pushed': pushed}));

  static String _encode(CaseFile file) => jsonEncode(file.toJson());

  /// The API takes these; null for anything else.
  static String? _fileType(Uint8List bytes) {
    bool starts(List<int> magic) =>
        bytes.length >= magic.length &&
        magic.indexed.every((byte) => bytes[byte.$1] == byte.$2);
    if (starts(const [0xFF, 0xD8, 0xFF])) return 'image/jpeg';
    if (starts(const [0x89, 0x50, 0x4E, 0x47])) return 'image/png';
    if (starts(const [0x25, 0x50, 0x44, 0x46])) return 'application/pdf';
    return null;
  }

  /// Equal as JSON, whatever the order of the keys.
  static bool _same(Object? a, Object? b) {
    if (a is Map && b is Map) {
      return a.length == b.length &&
          a.keys.every((key) => b.containsKey(key) && _same(a[key], b[key]));
    }
    if (a is List && b is List) {
      return a.length == b.length &&
          a.indexed.every((item) => _same(item.$2, b[item.$1]));
    }
    return a == b;
  }
}

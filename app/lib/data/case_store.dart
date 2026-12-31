import 'dart:convert';
import 'dart:typed_data';

import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:hive_ce_flutter/hive_ce_flutter.dart';
import 'package:uuid/uuid.dart';

import 'models.dart';

/// Why the store did not open as it should. The screens have to say so.
enum StoreProblem {
  /// Something saved could not be read and was removed.
  unreadable,

  /// This device cannot keep anything. What is saved lasts until the app closes.
  unavailable,
}

class PhotoTooLarge implements Exception {}

/// The saved files cannot be reached, so they were not removed.
class StoreUnavailable implements Exception {}

class CaseSummary {
  const CaseSummary(this.caseId, this.title, this.createdAt);

  final String caseId;
  final String title;
  final DateTime createdAt;
}

/// Cases, photos and settings, encrypted on the device with a key that is kept
/// in secure storage.
class CaseStore {
  CaseStore._(this._box, this._photos, this.problem);

  static const keyName = 'arogyaone_store_key';
  static const maxPhotoBytes = 10 * 1024 * 1024;

  static const _current = 'current';
  static const _casePrefix = 'case:';
  static const _settingPrefix = 'setting:';

  final Box<dynamic> _box;
  final BoxBase<Uint8List> _photos;
  final StoreProblem? problem;

  /// [path] is for tests. The app leaves it out.
  static Future<CaseStore> open({
    String? path,
    FlutterSecureStorage keys = const FlutterSecureStorage(),
  }) async {
    Box<dynamic>? cases;
    try {
      if (path == null) await Hive.initFlutter();

      final saved = await keys.read(key: keyName);
      var key = _decodeKey(saved);
      var problem = saved != null && key == null
          ? StoreProblem.unreadable
          : null;
      if (key == null) {
        key = Hive.generateSecureKey();
        await keys.write(key: keyName, value: base64Encode(key));
      }

      final cipher = HiveAesCipher(key);
      void lost() => problem = StoreProblem.unreadable;
      // One box at a time: bad photos must not take the cases with them.
      cases = await _openOrReplace<Box<dynamic>>(
        'cases',
        path,
        () => Hive.openBox('cases', path: path, encryptionCipher: cipher),
        lost,
      );
      final photos = await _openOrReplace(
        'photos',
        path,
        () => Hive.openLazyBox<Uint8List>(
          'photos',
          path: path,
          encryptionCipher: cipher,
        ),
        lost,
      );
      return CaseStore._(cases, photos, problem);
    } catch (_) {
      // No key storage or no disk. Leave what is there alone.
      await cases?.close();
      return CaseStore._(
        await Hive.openBox('cases_in_memory', bytes: Uint8List(0)),
        await Hive.openBox<Uint8List>('photos_in_memory', bytes: Uint8List(0)),
        StoreProblem.unavailable,
      );
    }
  }

  /// Opens a box, and starts it afresh only if what is in it cannot be decoded:
  /// the wrong key or damaged data. Any other failure may pass, so it is
  /// rethrown with the files untouched.
  static Future<T> _openOrReplace<T>(
    String name,
    String? path,
    Future<T> Function() open,
    void Function() lost,
  ) async {
    try {
      return await open();
    } catch (e) {
      if (e is! HiveError && e is! ArgumentError && e is! FormatException) {
        rethrow;
      }
      await Hive.deleteBoxFromDisk(name, path: path);
      lost();
      return open();
    }
  }

  static List<int>? _decodeKey(String? saved) {
    if (saved == null) return null;
    try {
      final key = base64Decode(saved);
      return key.length == 32 ? key : null;
    } on FormatException {
      return null;
    }
  }

  /// The case saved last.
  CaseFile? current() {
    final json = _json('$_casePrefix${_box.get(_current)}');
    return json == null ? null : CaseFile.fromJson(json);
  }

  /// The saved case [caseId], or null.
  CaseFile? load(String caseId) {
    final json = _json('$_casePrefix$caseId');
    return json == null ? null : CaseFile.fromJson(json);
  }

  /// Saves [file] and, unless [current] is false, makes it the current case.
  Future<void> save(CaseFile file, {bool current = true}) async {
    final json = file.toJson();
    final id = json['case_id'] as String;
    await _box.putAll({
      '$_casePrefix$id': jsonEncode(json),
      if (current) _current: id,
    });
  }

  /// Newest first.
  List<CaseSummary> list() => [
    for (final key in _box.keys.cast<String>())
      if (key.startsWith(_casePrefix)) _summary(_json(key)!),
  ]..sort((a, b) => b.createdAt.compareTo(a.createdAt));

  Map<String, dynamic>? _json(String key) {
    final text = _box.get(key) as String?;
    return text == null ? null : jsonDecode(text) as Map<String, dynamic>;
  }

  CaseSummary _summary(Map<String, dynamic> json) => CaseSummary(
    json['case_id'] as String,
    json['title'] as String,
    DateTime.parse(json['created_at'] as String),
  );

  /// Returns the new photo's ID. Throws [PhotoTooLarge].
  Future<String> savePhoto(Uint8List bytes) async {
    if (bytes.length > maxPhotoBytes) throw PhotoTooLarge();
    final id = const Uuid().v4();
    await _photos.put(id, bytes);
    return id;
  }

  Future<Uint8List?> photo(String id) async {
    final photos = _photos;
    return photos is LazyBox<Uint8List>
        ? photos.get(id)
        : (photos as Box<Uint8List>).get(id);
  }

  Object? getSetting(String key) => _box.get('$_settingPrefix$key');

  /// A null [value] removes the setting.
  Future<void> setSetting(String key, Object? value) => value == null
      ? _box.delete('$_settingPrefix$key')
      : _box.put('$_settingPrefix$key', value);

  /// Removes every case, photo and setting. Throws [StoreUnavailable] if only
  /// what is in memory could be removed.
  Future<void> clear() async {
    await _box.clear();
    await _photos.clear();
    if (problem == StoreProblem.unavailable) throw StoreUnavailable();
  }

  Future<void> close() async {
    await _box.close();
    await _photos.close();
  }
}

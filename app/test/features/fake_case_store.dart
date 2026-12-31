import 'dart:typed_data';

import 'package:arogyaone/data/case_store.dart';
import 'package:arogyaone/data/models.dart';

/// Keeps everything in memory, so widget tests do not wait for the disk.
class FakeCaseStore implements CaseStore {
  FakeCaseStore([this.saved]);

  CaseFile? saved;
  final photos = <String, Uint8List>{};
  final _settings = <String, Object?>{};
  bool photoFails = false;

  @override
  StoreProblem? problem;

  @override
  CaseFile? current() => saved;

  @override
  CaseFile? load(String caseId) => saved?.caseId == caseId ? saved : null;

  @override
  Future<void> save(CaseFile file, {bool current = true}) async => saved = file;

  @override
  List<CaseSummary> list() => const [];

  @override
  Future<String> savePhoto(Uint8List bytes) async {
    if (bytes.length > CaseStore.maxPhotoBytes) throw PhotoTooLarge();
    final id = 'photo-${photos.length + 1}';
    photos[id] = bytes;
    return id;
  }

  @override
  Future<Uint8List?> photo(String id) async {
    if (photoFails) throw StateError('cannot read');
    return photos[id];
  }

  @override
  Object? getSetting(String key) => _settings[key];

  @override
  Future<void> setSetting(String key, Object? value) async =>
      _settings[key] = value;

  @override
  Future<void> clear() async {}

  @override
  Future<void> close() async {}
}

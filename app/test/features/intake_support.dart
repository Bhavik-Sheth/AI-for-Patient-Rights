// Stand-ins shared by the screen tests. All data is made up.
import 'dart:typed_data';

import 'package:arogyaone/data/agent_api.dart';
import 'package:arogyaone/data/case_store.dart';
import 'package:arogyaone/data/events.dart';
import 'package:arogyaone/data/models.dart';
import 'package:plugin_platform_interface/plugin_platform_interface.dart';
import 'package:url_launcher_platform_interface/link.dart';
import 'package:url_launcher_platform_interface/url_launcher_platform_interface.dart';

/// Keeps everything in memory: real files do not finish inside a widget test.
class MemoryStore implements CaseStore {
  MemoryStore({this.saved, this.problem, bool consent = false}) {
    if (consent) settings['consent'] = true;
  }

  CaseFile? saved;
  final settings = <String, Object?>{};

  @override
  final StoreProblem? problem;

  @override
  CaseFile? current() => saved;

  @override
  CaseFile? load(String caseId) => saved?.caseId == caseId ? saved : null;

  @override
  Future<void> save(CaseFile file, {bool current = true}) async => saved = file;

  @override
  List<CaseSummary> list() => const [];

  @override
  Future<String> savePhoto(Uint8List bytes) async => 'photo';

  @override
  Future<Uint8List?> photo(String id) async => null;

  @override
  Object? getSetting(String key) => settings[key];

  @override
  Future<void> setSetting(String key, Object? value) async =>
      settings[key] = value;

  @override
  Future<void> clear() async {
    saved = null;
    settings.clear();
  }

  @override
  Future<void> close() async {}
}

/// Plays one scripted turn per request: its lines, then its failure if any.
/// The last turn repeats.
class LinesApi implements AgentApi {
  LinesApi(this.turns);

  final List<List<Object>> turns;
  final requests = <AgentRequest>[];

  @override
  Stream<AgentEvent> send(AgentRequest request) async* {
    final turn = turns[requests.length.clamp(0, turns.length - 1)];
    requests.add(request);
    for (final line in turn) {
      if (line is AgentFailure) throw line;
      yield AgentEvent.fromJson(line as Json, language: request.language)!;
    }
  }
}

class RecordingLauncher extends UrlLauncherPlatform
    with MockPlatformInterfaceMixin {
  final launched = <String>[];

  @override
  LinkDelegate? get linkDelegate => null;

  @override
  Future<bool> launchUrl(String url, LaunchOptions options) async {
    launched.add(url);
    return true;
  }
}

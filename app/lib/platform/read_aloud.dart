import 'package:flutter_tts/flutter_tts.dart';

/// The device's voice.
abstract class ReadAloud {
  /// There is a voice for [lang] (`en` or `hi`).
  Future<bool> supports(String lang);

  /// Completes when the voice finishes. It may never complete if stopped.
  Future<void> speak(String text, String lang);
  Future<void> stop();
}

/// Tests replace this.
ReadAloud readAloud = TtsReadAloud();

class TtsReadAloud implements ReadAloud {
  FlutterTts? _engine;
  FlutterTts get _tts => _engine ??= FlutterTts();

  @override
  Future<bool> supports(String lang) async => await _voice(lang) != null;

  @override
  Future<void> speak(String text, String lang) async {
    final voice = await _voice(lang);
    if (voice == null) return;
    await _tts.awaitSpeakCompletion(true);
    await _tts.setLanguage(voice);
    await _tts.speak(text);
  }

  @override
  Future<void> stop() async => _engine?.stop();

  /// The Indian voice for [lang] if there is one, else any voice for it.
  Future<String?> _voice(String lang) async {
    try {
      // A browser lists its voices a moment after it is first asked.
      for (var tries = 0; tries < 5; tries++) {
        final all = [
          for (final voice in (await _tts.getLanguages as List?) ?? const [])
            '$voice',
        ];
        if (all.isNotEmpty) {
          String tag(String voice) => voice.toLowerCase().replaceAll('_', '-');
          final mine = all.where((v) => tag(v).split('-').first == lang);
          return mine.where((v) => tag(v) == '$lang-in').firstOrNull ??
              mine.firstOrNull;
        }
        await Future<void>.delayed(const Duration(milliseconds: 200));
      }
    } catch (_) {
      // No speech on this device.
    }
    return null;
  }
}

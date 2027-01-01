/// Speech to text, behind an interface because browsers and Android differ.
library;

import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:speech_to_text/speech_to_text.dart';

abstract class VoiceInput {
  /// False where there is no speech recognition or no microphone to use.
  Future<bool> available();

  /// True if calling [available] now would bring up the system's question
  /// about the microphone.
  Future<bool> wouldAsk();

  /// The words heard so far, each event replacing the last. [lang] is `en` or
  /// `hi`. Ends when listening ends.
  Stream<String> listen(String lang);

  Future<void> stop();
}

/// The one the app uses: the plugin underneath is a single recogniser.
final VoiceInput voiceInput = SpeechVoiceInput();

/// The device's or the browser's recogniser. In a browser the audio goes to the
/// browser maker's service.
class SpeechVoiceInput implements VoiceInput {
  SpeechVoiceInput([SpeechToText? speech]) : _speech = speech ?? SpeechToText();

  /// The errors after which trying again is no use.
  static const _noMic = {
    'not-allowed',
    'service-not-allowed',
    'audio-capture',
    'speech_not_supported',
    'error_permission',
    'error_audio_error',
  };

  final SpeechToText _speech;
  StreamController<String>? _words;
  var _micRefused = false;

  @override
  Future<bool> wouldAsk() async {
    // A browser asks only when it starts to listen.
    if (kIsWeb) return false;
    try {
      return !await _speech.hasPermission;
    } catch (_) {
      return false;
    }
  }

  @override
  Future<bool> available() async {
    if (_micRefused) return false;
    try {
      return await _speech.initialize(
        onError: (error) {
          if (_noMic.contains(error.errorMsg)) _micRefused = true;
          _words?.addError(error);
          _end();
        },
        onStatus: (status) {
          if (status == SpeechToText.doneStatus) _end();
          // The plugin can keep `done` back after a part result. The last
          // words come within two seconds of the microphone going quiet.
          if (status == SpeechToText.notListeningStatus) {
            final words = _words;
            Timer(const Duration(seconds: 3), () {
              if (identical(words, _words)) _end();
            });
          }
        },
      );
    } catch (_) {
      return false;
    }
  }

  @override
  Stream<String> listen(String lang) {
    _end();
    final words = _words = StreamController<String>();
    _start(lang, words);
    return words.stream;
  }

  Future<void> _start(String lang, StreamController<String> words) async {
    try {
      if (!await available()) throw StateError('No speech recognition');
      await _speech.listen(
        onResult: (result) {
          if (identical(words, _words)) words.add(result.recognizedWords);
        },
        listenOptions: SpeechListenOptions(
          localeId: lang == 'hi' ? 'hi-IN' : 'en-IN',
          cancelOnError: true,
        ),
      );
    } catch (error) {
      if (!identical(words, _words)) return;
      words.addError(error);
      _end();
    }
  }

  @override
  Future<void> stop() async {
    _end();
    try {
      await _speech.stop();
    } catch (_) {
      // Nothing was listening.
    }
  }

  void _end() {
    _words?.close();
    _words = null;
  }
}

import 'dart:async';
import 'dart:convert';

import 'package:arogyaone/l10n/app_localizations.dart';
import 'package:arogyaone/platform/mic_button.dart';
import 'package:arogyaone/platform/voice_input.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:plugin_platform_interface/plugin_platform_interface.dart';
import 'package:speech_to_text/speech_to_text.dart';
import 'package:speech_to_text_platform_interface/speech_to_text_platform_interface.dart';

class FakeVoice implements VoiceInput {
  bool works = true;
  bool stopped = false;
  var checks = 0;
  bool asks = false;
  String? language;
  StreamController<String>? words;

  @override
  Future<bool> wouldAsk() async => asks;

  @override
  Future<bool> available() async {
    checks++;
    return works;
  }

  @override
  Stream<String> listen(String lang) {
    language = lang;
    stopped = false;
    return (words = StreamController<String>()).stream;
  }

  @override
  Future<void> stop() async => stopped = true;
}

/// The recogniser under the plugin.
class FakeRecogniser extends SpeechToTextPlatform
    with MockPlatformInterfaceMixin {
  bool works = true;
  String? localeId;
  var stops = 0;

  @override
  Future<bool> initialize({
    debugLogging = false,
    List<SpeechConfigOption>? options,
  }) async => works;

  @override
  Future<bool> listen({
    String? localeId,
    partialResults = true,
    onDevice = false,
    int listenMode = 0,
    sampleRate = 0,
    SpeechListenOptions? options,
  }) async {
    this.localeId = localeId;
    onStatus!('listening');
    return true;
  }

  @override
  Future<void> stop() async => stops++;

  @override
  Future<void> cancel() async {}

  bool allowed = false;

  @override
  Future<bool> hasPermission() async => allowed;

  void hear(String words, {bool last = false}) => onTextRecognition!(
    jsonEncode({
      'alternates': [
        {'recognizedWords': words, 'confidence': 0.9},
      ],
      'resultType': last ? 2 : 0,
    }),
  );

  void fail(String code) =>
      onError!(jsonEncode({'errorMsg': code, 'permanent': false}));
}

final mic = find.byType(IconButton);

void main() {
  late FakeVoice voice;
  late TextEditingController box;
  var submitted = 0;

  setUp(() {
    voice = FakeVoice();
    box = TextEditingController();
    submitted = 0;
  });

  Future<void> pump(
    WidgetTester tester, {
    String language = 'en',
    bool consented = true,
    Future<bool> Function()? ask,
  }) async {
    await tester.pumpWidget(
      MaterialApp(
        localizationsDelegates: const [
          AppLocalizations.delegate,
          ...GlobalMaterialLocalizations.delegates,
        ],
        home: Scaffold(
          body: Row(
            children: [
              Expanded(
                child: TextField(
                  controller: box,
                  onSubmitted: (_) => submitted++,
                ),
              ),
              MicButton(
                controller: box,
                language: language,
                consented: consented,
                ask: ask ?? () async => true,
                voice: voice,
              ),
            ],
          ),
        ),
      ),
    );
    await tester.pumpAndSettle();
  }

  Future<void> say(WidgetTester tester, String words) async {
    voice.words!.add(words);
    await tester.pump();
  }

  testWidgets('no microphone: no mic button, and typing works', (tester) async {
    voice.works = false;
    await pump(tester);
    expect(mic, findsNothing);
    await tester.enterText(find.byType(TextField), 'Typed by hand');
    expect(box.text, 'Typed by hand');
  });

  testWidgets('the recogniser is not touched until the user agrees', (
    tester,
  ) async {
    var agrees = false;
    await pump(tester, consented: false, ask: () async => agrees);
    // Starting it can ask for the microphone, so the button shows without that.
    expect(voice.checks, 0);
    await tester.tap(mic);
    await tester.pumpAndSettle();
    expect(voice.checks, 0);
    expect(voice.words, isNull);

    agrees = true;
    await tester.tap(mic);
    await tester.pump();
    await say(tester, 'we are held');
    expect(box.text, 'we are held');
  });

  testWidgets('a phone that has not allowed the microphone is not asked yet', (
    tester,
  ) async {
    voice.asks = true;
    await pump(tester);
    // Checking would bring up the system's question before any tap.
    expect(voice.checks, 0);
    await tester.tap(mic);
    await tester.pump();
    await say(tester, 'we are held');
    expect(box.text, 'we are held');
  });

  testWidgets('no microphone after agreeing: says so and goes away', (
    tester,
  ) async {
    voice.works = false;
    await pump(tester, consented: false);
    await tester.tap(mic);
    await tester.pumpAndSettle();
    expect(voice.words, isNull);
    expect(mic, findsNothing);
    expect(
      find.text('Could not hear you. You can type instead.'),
      findsOneWidget,
    );
  });

  testWidgets('speech fills the box and is never sent by itself', (
    tester,
  ) async {
    await pump(tester, language: 'hi');
    expect(find.byTooltip('Speak'), findsOneWidget);
    await tester.tap(mic);
    await tester.pump();
    expect(voice.language, 'hi');

    await say(tester, 'they will');
    await say(tester, 'they will not let us go');
    expect(box.text, 'they will not let us go');
    expect(box.selection.baseOffset, box.text.length);

    await voice.words!.close();
    await tester.pumpAndSettle();
    expect(find.byTooltip('Speak'), findsOneWidget);
    expect(submitted, 0);
  });

  testWidgets('speech is added after what was typed', (tester) async {
    box.text = 'At Sample Hospital';
    await pump(tester);
    await tester.tap(mic);
    await say(tester, '');
    expect(box.text, 'At Sample Hospital');
    await say(tester, 'we are held');
    expect(box.text, 'At Sample Hospital we are held');
  });

  testWidgets('the button stops listening', (tester) async {
    await pump(tester);
    await tester.tap(mic);
    await tester.pump();
    await tester.tap(find.byTooltip('Stop listening'));
    await tester.pumpAndSettle();
    expect(voice.stopped, isTrue);
    expect(find.byTooltip('Speak'), findsOneWidget);
  });

  testWidgets('a box typed in or cleared while listening is left alone', (
    tester,
  ) async {
    await pump(tester);
    await tester.tap(mic);
    await say(tester, 'heard');
    box.clear();
    await say(tester, 'heard again');
    expect(box.text, '');
    expect(voice.stopped, isTrue);
  });

  testWidgets('leaving the screen stops listening', (tester) async {
    await pump(tester);
    await tester.tap(mic);
    await tester.pump();
    await tester.pumpWidget(const SizedBox());
    expect(voice.stopped, isTrue);
  });

  testWidgets('a failure says so, and hides a mic that cannot be used', (
    tester,
  ) async {
    await pump(tester);
    await tester.tap(mic);
    voice.words!.addError(Exception('no speech'));
    await tester.pumpAndSettle();
    expect(
      find.text('Could not hear you. You can type instead.'),
      findsOneWidget,
    );
    expect(mic, findsOneWidget);

    await tester.tap(mic);
    voice.works = false;
    voice.words!.addError(Exception('not allowed'));
    await tester.pumpAndSettle();
    expect(mic, findsNothing);
  });

  group('SpeechVoiceInput', () {
    late FakeRecogniser recogniser;
    late SpeechVoiceInput input;
    late List<String> heard;
    late List<Object> errors;
    late bool ended;

    setUp(() {
      SpeechToTextPlatform.instance = recogniser = FakeRecogniser();
      input = SpeechVoiceInput(SpeechToText.withMethodChannel());
      heard = [];
      errors = [];
      ended = false;
    });

    Future<void> settle() => Future<void>.delayed(Duration.zero);

    Future<void> listen(String lang) async {
      input
          .listen(lang)
          .listen(heard.add, onError: errors.add, onDone: () => ended = true);
      await settle();
    }

    test('is not available where there is no recogniser', () async {
      recogniser.works = false;
      expect(await input.available(), isFalse);
    });

    test('knows that a check would ask for the microphone', () async {
      expect(await input.wouldAsk(), isTrue);
      recogniser.allowed = true;
      expect(await input.wouldAsk(), isFalse);
    });

    test('passes on the words until the recogniser is done', () async {
      await listen('hi');
      expect(recogniser.localeId, 'hi-IN');
      recogniser.hear('one');
      recogniser.hear('one two', last: true);
      recogniser.onStatus!('done');
      await settle();
      expect(heard, ['one', 'one two']);
      expect(ended, isTrue);
    });

    test('stop() ends the words', () async {
      await listen('en');
      expect(recogniser.localeId, 'en-IN');
      await input.stop();
      await settle();
      expect(recogniser.stops, 1);
      expect(ended, isTrue);
    });

    test('a passing error ends the words and leaves the mic', () async {
      await listen('en');
      recogniser.fail('no-speech');
      await settle();
      expect(errors, hasLength(1));
      expect(ended, isTrue);
      expect(await input.available(), isTrue);
    });

    test('a refused or missing microphone makes it unavailable', () async {
      for (final code in ['not-allowed', 'audio-capture']) {
        input = SpeechVoiceInput(SpeechToText.withMethodChannel());
        await listen('en');
        recogniser.fail(code);
        await settle();
        expect(await input.available(), isFalse, reason: code);
      }
    });
  });
}

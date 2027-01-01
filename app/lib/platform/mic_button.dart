import 'dart:async';

import 'package:material_ui/material_ui.dart';

import '../l10n/app_localizations.dart';
import 'voice_input.dart';

/// A button that writes what is said into [controller], after what is there.
/// It never sends. Where there is no microphone it takes no space.
class MicButton extends StatefulWidget {
  const MicButton({
    super.key,
    required this.controller,
    required this.language,
    required this.consented,
    required this.ask,
    this.voice,
  });

  final TextEditingController controller;

  /// `en` or `hi`.
  final String language;

  /// The user has already agreed to speech leaving the device. Until then the
  /// recogniser is not started at all: starting it can ask for the microphone.
  final bool consented;

  /// Asks for that agreement when the button is tapped. True if it is given.
  final Future<bool> Function() ask;

  /// For tests. The app leaves it out.
  final VoiceInput? voice;

  @override
  State<MicButton> createState() => _MicButtonState();
}

class _MicButtonState extends State<MicButton> {
  late final _voice = widget.voice ?? voiceInput;
  // Before consent nothing can be checked, so the button shows to be tapped.
  late var _available = !widget.consented;
  var _asking = false;
  StreamSubscription<String>? _words;

  @override
  void initState() {
    super.initState();
    if (widget.consented) _check();
  }

  @override
  void dispose() {
    if (_words != null) {
      _words!.cancel();
      _voice.stop();
    }
    super.dispose();
  }

  Future<void> _check() async {
    // The system's question waits for a tap, so until then the button shows.
    final available = await _voice.wouldAsk() || await _voice.available();
    if (mounted) setState(() => _available = available);
  }

  Future<void> _tap() async {
    if (_asking) return;
    if (widget.consented) return _start();
    _asking = true;
    try {
      if (!await widget.ask() || !mounted) return;
      final available = await _voice.available();
      if (!mounted) return;
      if (available) return _start();
      _sayFailed();
      setState(() => _available = false);
    } finally {
      _asking = false;
    }
  }

  void _sayFailed() => ScaffoldMessenger.of(context).showSnackBar(
    SnackBar(content: Text(AppLocalizations.of(context).voiceFailed)),
  );

  void _start() {
    final controller = widget.controller;
    final before = controller.text;
    var written = before;
    final words = _voice.listen(widget.language);
    setState(() {
      _words = words.listen(
        (heard) {
          // Typed in or cleared since: the box is the user's again.
          if (controller.text != written) return _stop();
          if (heard.isEmpty) return;
          written = before.isEmpty ? heard : '$before $heard';
          controller.value = TextEditingValue(
            text: written,
            selection: TextSelection.collapsed(offset: written.length),
          );
        },
        onError: (Object _) {
          if (!mounted) return;
          _sayFailed();
          _finish();
          _check();
        },
        onDone: _finish,
        cancelOnError: true,
      );
    });
  }

  void _stop() {
    _voice.stop();
    _finish();
  }

  void _finish() {
    _words?.cancel();
    if (mounted) setState(() => _words = null);
  }

  @override
  Widget build(BuildContext context) {
    if (!_available) return const SizedBox.shrink();
    final l10n = AppLocalizations.of(context);
    final listening = _words != null;
    return IconButton(
      icon: Icon(listening ? Icons.stop : Icons.mic),
      tooltip: listening ? l10n.stopListening : l10n.speak,
      onPressed: listening ? _stop : _tap,
    );
  }
}

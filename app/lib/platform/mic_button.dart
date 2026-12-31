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
    this.voice,
  });

  final TextEditingController controller;

  /// `en` or `hi`.
  final String language;

  /// For tests. The app leaves it out.
  final VoiceInput? voice;

  @override
  State<MicButton> createState() => _MicButtonState();
}

class _MicButtonState extends State<MicButton> {
  late final _voice = widget.voice ?? voiceInput;
  var _available = false;
  StreamSubscription<String>? _words;

  @override
  void initState() {
    super.initState();
    _check();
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
    final available = await _voice.available();
    if (mounted) setState(() => _available = available);
  }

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
          ScaffoldMessenger.of(context).showSnackBar(
            SnackBar(content: Text(AppLocalizations.of(context).voiceFailed)),
          );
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
      onPressed: listening ? _stop : _start,
    );
  }
}

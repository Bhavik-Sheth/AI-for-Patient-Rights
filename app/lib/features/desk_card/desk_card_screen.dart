import 'package:material_ui/material_ui.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../app_scaffold.dart';
import '../../data/case_controller.dart';
import '../../data/models.dart';
import '../../l10n/app_localizations.dart';
import '../../placeholder_body.dart';
import '../../platform/read_aloud.dart';
import '../case/day_and_time.dart';

/// The card to hold up at the desk. It needs nothing but the saved case.
class DeskCardScreen extends StatelessWidget {
  const DeskCardScreen({super.key, required this.id});

  final String id;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final cases = CaseScope.of(context);
    final card = cases.file.deskCards
        .where((card) => card.id == id)
        .firstOrNull;
    return AppScaffold(
      title: l10n.deskCardTitle,
      body: card == null
          ? PlaceholderBody(l10n.deskCardMissing)
          : _CardView(card, language: cases.language),
    );
  }
}

class _CardView extends StatefulWidget {
  const _CardView(this.card, {required this.language});

  final DeskCard card;
  final String language;

  @override
  State<_CardView> createState() => _CardViewState();
}

class _CardViewState extends State<_CardView> {
  late String _language = _hasHindi ? widget.language : 'en';
  var _canSpeak = false;
  var _speaking = false;

  /// Counts what was asked of the voice, so a late end changes nothing.
  var _turn = 0;

  bool get _hasHindi =>
      widget.card.title.hi != null &&
      widget.card.lines.every((line) => line.hi != null);

  @override
  void initState() {
    super.initState();
    _findVoice();
  }

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    // Another screen was opened on top of this one.
    if (ModalRoute.isCurrentOf(context) == false) _stop();
  }

  @override
  void dispose() {
    readAloud.stop();
    super.dispose();
  }

  Future<void> _findVoice() async {
    final language = _language;
    final found = await readAloud.supports(language);
    if (mounted && language == _language) setState(() => _canSpeak = found);
  }

  void _stop() {
    if (!_speaking) return;
    _turn++;
    _speaking = false;
    readAloud.stop();
  }

  void _switchLanguage() {
    setState(() {
      _stop();
      _language = _language == 'hi' ? 'en' : 'hi';
      _canSpeak = false;
    });
    _findVoice();
  }

  Future<void> _speak() async {
    final turn = ++_turn;
    setState(() => _speaking = true);
    final card = widget.card;
    try {
      await readAloud.speak(
        [card.title, ...card.lines].map((t) => t.of(_language)).join('\n'),
        _language,
      );
    } catch (_) {
      // The button comes back.
    }
    if (mounted && turn == _turn) setState(() => _speaking = false);
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final card = widget.card;
    final buttons = OutlinedButton.styleFrom(
      foregroundColor: Colors.black,
      minimumSize: const Size(48, 48),
    );
    return ColoredBox(
      color: Colors.white,
      child: LayoutBuilder(
        builder: (context, size) => Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Padding(
              padding: const EdgeInsets.fromLTRB(16, 8, 16, 0),
              child: Wrap(
                alignment: WrapAlignment.end,
                spacing: 8,
                children: [
                  if (_hasHindi)
                    OutlinedButton.icon(
                      style: buttons,
                      icon: const Icon(Icons.translate),
                      // Each language is named in its own script.
                      label: Text(
                        _language == 'hi'
                            ? l10n.languageEnglish
                            : l10n.languageHindi,
                      ),
                      onPressed: _switchLanguage,
                    ),
                  if (_canSpeak)
                    OutlinedButton.icon(
                      style: buttons,
                      icon: Icon(_speaking ? Icons.stop : Icons.volume_up),
                      label: Text(
                        _speaking ? l10n.stopReading : l10n.readAloud,
                      ),
                      onPressed: _speaking ? () => setState(_stop) : _speak,
                    ),
                ],
              ),
            ),
            Expanded(
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: _FillingText(
                  title: card.title.of(_language),
                  lines: [for (final line in card.lines) line.of(_language)],
                ),
              ),
            ),
            ConstrainedBox(
              constraints: BoxConstraints(maxHeight: size.maxHeight * 0.35),
              child: _Proof(card),
            ),
          ],
        ),
      ),
    );
  }
}

/// The title and lines in the largest size at which they all fit. Longer than
/// that at the smallest size, they scroll. The system's text size is not
/// applied: the text is already as large as there is room for.
class _FillingText extends StatelessWidget {
  const _FillingText({required this.title, required this.lines});

  static const _smallest = 20;
  static const _largest = 96;

  final String title;
  final List<String> lines;

  @override
  Widget build(BuildContext context) {
    final base = DefaultTextStyle.of(context).style;
    TextStyle style(int size, {bool bold = false}) => base.merge(
      TextStyle(
        color: Colors.black,
        fontSize: size.toDouble(),
        height: 1.25,
        fontWeight: bold ? FontWeight.w800 : FontWeight.w600,
      ),
    );

    return LayoutBuilder(
      builder: (context, box) {
        bool fits(int size) {
          var height = 0.0;
          for (final (index, text) in [title, ...lines].indexed) {
            final painter = TextPainter(
              text: TextSpan(
                text: text,
                style: style(size, bold: index == 0),
              ),
              textAlign: TextAlign.center,
              textDirection: TextDirection.ltr,
            )..layout(maxWidth: box.maxWidth);
            // A word wider than the screen would be broken in two.
            final tooWide = painter.minIntrinsicWidth > box.maxWidth;
            height += painter.height + (index == 0 ? 0 : size / 2);
            painter.dispose();
            if (tooWide || height > box.maxHeight) return false;
          }
          return true;
        }

        var low = _smallest;
        var high = _largest;
        while (low < high) {
          final middle = (low + high + 1) ~/ 2;
          fits(middle) ? low = middle : high = middle - 1;
        }
        final size = low;

        return Center(
          child: SingleChildScrollView(
            key: const Key('desk-card-text'),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Text(
                  title,
                  key: const Key('desk-card-title'),
                  textAlign: TextAlign.center,
                  textScaler: TextScaler.noScaling,
                  style: style(size, bold: true),
                ),
                for (final line in lines)
                  Padding(
                    padding: EdgeInsets.only(top: size / 2),
                    child: Text(
                      line,
                      textAlign: TextAlign.center,
                      textScaler: TextScaler.noScaling,
                      style: style(size),
                    ),
                  ),
              ],
            ),
          ),
        );
      },
    );
  }
}

/// The exact words the card rests on, and where they are from.
class _Proof extends StatelessWidget {
  const _Proof(this.card);

  final DeskCard card;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final source = card.source;
    final url = Uri.tryParse(source.url);
    const black = TextStyle(color: Colors.black);

    Future<void> open() async {
      final messenger = ScaffoldMessenger.of(context);
      if (url == null || !await launchUrl(url)) {
        messenger.showSnackBar(SnackBar(content: Text(l10n.couldNotOpenLink)));
      }
    }

    return SingleChildScrollView(
      padding: const EdgeInsets.fromLTRB(16, 0, 16, 8),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          const Divider(color: Colors.black),
          Text('“${card.quote}”', style: black),
          const SizedBox(height: 8),
          Text(
            source.section == null
                ? source.title
                : l10n.sourceSection(source.title, source.section!),
            style: black.copyWith(fontWeight: FontWeight.w700),
          ),
          TextButton(
            style: TextButton.styleFrom(
              alignment: AlignmentDirectional.centerStart,
              padding: EdgeInsets.zero,
              foregroundColor: Colors.black,
              // Built on the theme's style, which has the Devanagari font.
              textStyle: Theme.of(context).textTheme.labelLarge
                  ?.copyWith(decoration: TextDecoration.underline),
            ),
            onPressed: open,
            child: Text(
              l10n.sourceChecked(
                url?.host ?? source.url,
                checkedDate(context, source.checkedOn),
              ),
            ),
          ),
        ],
      ),
    );
  }
}

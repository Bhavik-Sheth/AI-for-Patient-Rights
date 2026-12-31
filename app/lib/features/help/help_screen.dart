import 'package:material_ui/material_ui.dart';

import '../../app_scaffold.dart';
import '../../l10n/app_localizations.dart';
import '../../placeholder_body.dart';

class HelpScreen extends StatelessWidget {
  const HelpScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    return AppScaffold(
      title: l10n.tabHelp,
      tab: 2,
      body: PlaceholderBody(l10n.helpComing),
    );
  }
}

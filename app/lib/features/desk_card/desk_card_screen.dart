import 'package:material_ui/material_ui.dart';

import '../../app_scaffold.dart';
import '../../l10n/app_localizations.dart';
import '../../placeholder_body.dart';

class DeskCardScreen extends StatelessWidget {
  const DeskCardScreen({super.key, required this.id});

  final String id;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    return AppScaffold(
      title: l10n.deskCardTitle,
      body: PlaceholderBody(l10n.notBuilt),
    );
  }
}

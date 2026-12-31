import 'package:material_ui/material_ui.dart';

import '../../app_scaffold.dart';
import '../../l10n/app_localizations.dart';
import '../../placeholder_body.dart';

class InsuranceScreen extends StatelessWidget {
  const InsuranceScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    return AppScaffold(
      title: l10n.tabInsurance,
      tab: 3,
      body: PlaceholderBody(l10n.insuranceComing),
    );
  }
}

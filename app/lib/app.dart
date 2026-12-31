import 'package:material_ui/material_ui.dart';

import 'data/case_controller.dart';
import 'l10n/app_localizations.dart';
import 'router.dart';
import 'theme.dart';

class ArogyaApp extends StatefulWidget {
  const ArogyaApp({super.key, this.initialLocation});

  /// Where to start. Null follows the browser's address.
  final String? initialLocation;

  @override
  State<ArogyaApp> createState() => _ArogyaAppState();
}

class _ArogyaAppState extends State<ArogyaApp> {
  late final _router = createRouter(initialLocation: widget.initialLocation);

  @override
  void dispose() {
    _router.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return MaterialApp.router(
      debugShowCheckedModeBanner: false,
      onGenerateTitle: (context) => AppLocalizations.of(context).appName,
      theme: appTheme,
      routerConfig: _router,
      locale: Locale(CaseScope.of(context).language),
      localizationsDelegates: const [
        AppLocalizations.delegate,
        ...GlobalMaterialLocalizations.delegates,
      ],
      supportedLocales: AppLocalizations.supportedLocales,
    );
  }
}

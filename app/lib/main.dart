import 'package:flutter/foundation.dart';
import 'package:flutter/semantics.dart';
import 'package:material_ui/material_ui.dart';

import 'app.dart';
import 'data/agent_api.dart';
import 'data/auth_service.dart';
import 'data/case_controller.dart';
import 'data/case_store.dart';
import 'data/timers.dart';
import 'features/account/account.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  // Lets browser tools and screen readers see the screen.
  if (kIsWeb) SemanticsBinding.instance.ensureSemantics();
  final cases = CaseController(createAgentApi(), await CaseStore.open());
  final account = Account(await createAuthService(), cases);
  watchTimers(cases);
  runApp(
    CaseScope(
      controller: cases,
      child: AccountScope(account: account, child: const ArogyaApp()),
    ),
  );
}

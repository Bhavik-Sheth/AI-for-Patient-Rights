import 'package:flutter/foundation.dart';
import 'package:flutter/semantics.dart';
import 'package:material_ui/material_ui.dart';

import 'app.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  // Lets browser tools and screen readers see the screen.
  if (kIsWeb) SemanticsBinding.instance.ensureSemantics();
  runApp(const ArogyaApp());
}

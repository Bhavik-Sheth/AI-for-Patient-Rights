import 'package:material_ui/material_ui.dart';

import '../../data/case_controller.dart';
import '../../platform/mic_button.dart';
import 'turn_widgets.dart';

/// Voice input for the message box. It only fills [controller]; nothing is sent
/// without a tap on Send. What is said leaves the device, so it asks for consent
/// before it listens.
class MicSlot extends StatelessWidget {
  const MicSlot({super.key, required this.controller});

  final TextEditingController controller;

  @override
  Widget build(BuildContext context) {
    final cases = CaseScope.of(context);
    return MicButton(
      controller: controller,
      language: cases.language,
      consented: cases.consent,
      ask: () => ensureConsent(context),
    );
  }
}

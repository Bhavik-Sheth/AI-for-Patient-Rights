import 'package:material_ui/material_ui.dart';

import '../../data/case_controller.dart';
import '../../platform/mic_button.dart';

/// Voice input for the message box. It only fills [controller]; nothing is sent
/// without a tap on Send.
class MicSlot extends StatelessWidget {
  const MicSlot({super.key, required this.controller});

  final TextEditingController controller;

  @override
  Widget build(BuildContext context) => MicButton(
    controller: controller,
    language: CaseScope.of(context).language,
  );
}

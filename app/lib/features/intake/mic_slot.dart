import 'package:material_ui/material_ui.dart';

/// Where the mic button goes (voice input). It only fills [controller]; nothing
/// is sent without a tap on Send.
class MicSlot extends StatelessWidget {
  const MicSlot({super.key, required this.controller});

  final TextEditingController controller;

  @override
  Widget build(BuildContext context) => const SizedBox.shrink();
}

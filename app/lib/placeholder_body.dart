import 'package:material_ui/material_ui.dart';

/// One line of text for a screen that is still to come.
class PlaceholderBody extends StatelessWidget {
  const PlaceholderBody(this.text, {super.key});

  final String text;

  @override
  Widget build(BuildContext context) {
    return Center(
      child: SingleChildScrollView(
        padding: const EdgeInsets.all(24),
        child: Text(
          text,
          textAlign: TextAlign.center,
          style: Theme.of(context).textTheme.bodyLarge,
        ),
      ),
    );
  }
}

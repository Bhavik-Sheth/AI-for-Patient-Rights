import 'dart:typed_data';

import 'package:image_picker/image_picker.dart';

/// The bytes of the photo the user chose, or null if none. Tests replace this.
Future<Uint8List?> Function() pickPhoto = () async {
  final file = await ImagePicker().pickImage(
    source: ImageSource.gallery,
    maxWidth: 2000,
    imageQuality: 85,
  );
  return file?.readAsBytes();
};

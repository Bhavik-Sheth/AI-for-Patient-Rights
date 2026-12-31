/// Getting a piece of text out of the app: the share sheet, or a file.
library;

import 'dart:convert';

import 'package:flutter/foundation.dart';
import 'package:share_plus/share_plus.dart';

class TextExport {
  const TextExport();

  /// False if this device or browser cannot share. Closing the share sheet is
  /// not a failure.
  Future<bool> share(String text, {required String subject}) async {
    try {
      await SharePlus.instance.share(
        ShareParams(
          text: text,
          subject: subject,
          // The app copies instead, rather than opening a mail program.
          mailToFallbackEnabled: false,
        ),
      );
      return true;
    } catch (_) {
      return false;
    }
  }

  /// A download in the browser. Elsewhere the file goes to the share sheet,
  /// from where it can be saved.
  Future<void> download(String name, String text) async {
    final file = XFile.fromData(
      utf8.encode(text),
      mimeType: 'text/plain',
      name: name,
    );
    if (kIsWeb) return file.saveTo(name);
    await SharePlus.instance.share(
      ShareParams(files: [file], fileNameOverrides: [name]),
    );
  }
}

/// Tests replace it.
TextExport textExport = const TextExport();

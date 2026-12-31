// The Hindi file has to keep up with the English one.
import 'dart:convert';
import 'dart:io';

import 'package:flutter_test/flutter_test.dart';

Map<String, String> messages(String language) {
  final file = File('lib/l10n/app_$language.arb');
  final json = jsonDecode(file.readAsStringSync()) as Map<String, dynamic>;
  return {
    for (final MapEntry(:key, :value) in json.entries)
      if (!key.startsWith('@')) key: value as String,
  };
}

/// Names that are written the same in both languages.
const same = {'appName', 'languageEnglish', 'languageHindi', 'helplineNumber'};

/// The `{name}` placeholders and the `select` and `plural` branches.
Set<String> shape(String message) => {
  for (final match in RegExp(r'(?<![\w=])\{(\w+)[},]').allMatches(message))
    '{${match[1]}}',
  for (final match in RegExp(r'(=\d+|\w+)\{').allMatches(message))
    '${match[1]} branch',
};

void main() {
  final english = messages('en');
  final hindi = messages('hi');

  test('every English key is in the Hindi file, and no others', () {
    expect(
      english.keys.toSet().difference(hindi.keys.toSet()),
      isEmpty,
      reason: 'keys missing from app_hi.arb',
    );
    expect(
      hindi.keys.toSet().difference(english.keys.toSet()),
      isEmpty,
      reason: 'keys that app_en.arb does not have',
    );
  });

  test('Hindi messages keep the placeholders and branches', () {
    for (final MapEntry(:key, :value) in english.entries) {
      expect(shape(hindi[key] ?? ''), shape(value), reason: key);
    }
  });

  test('no Hindi message was left in English', () {
    final left = [
      for (final MapEntry(:key, :value) in hindi.entries)
        if (!same.contains(key) && !RegExp(r'[ऀ-ॿ]').hasMatch(value)) key,
    ];
    expect(left, isEmpty);
  });
}

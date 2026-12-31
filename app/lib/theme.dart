import 'package:material_ui/material_ui.dart';

// Colours from frontend/tailwind.config.js.
const background = Color(0xFFFFF8F5);
const primary = Color(0xFF8F4E00);
const action = Color(0xFFFF9933);
const onAction = Color(0xFF2E1500);
const errorRed = Color(0xFFBA1A1A);
const onSurface = Color(0xFF231A13);
const outline = Color(0xFFDBC2B0);

const _touchTarget = Size(48, 48);

final appTheme = ThemeData(
  colorScheme: ColorScheme.fromSeed(seedColor: primary).copyWith(
    primary: primary,
    onPrimary: Colors.white,
    primaryContainer: action,
    onPrimaryContainer: onAction,
    secondaryContainer: const Color(0xFFFFDCC2),
    onSecondaryContainer: onAction,
    surface: background,
    onSurface: onSurface,
    error: errorRed,
    onError: Colors.white,
    outlineVariant: outline,
  ),
  scaffoldBackgroundColor: background,
  // Bundled, so that a browser does not have to fetch a font to show Hindi.
  fontFamilyFallback: const ['NotoSansDevanagari'],
  materialTapTargetSize: MaterialTapTargetSize.padded,
  appBarTheme: const AppBarThemeData(
    backgroundColor: background,
    elevation: 0,
    scrolledUnderElevation: 0,
  ),
  cardTheme: const CardThemeData(
    color: Colors.white,
    elevation: 0,
    margin: EdgeInsets.only(bottom: 12),
    clipBehavior: Clip.antiAlias,
    shape: RoundedRectangleBorder(
      side: BorderSide(color: outline),
      borderRadius: BorderRadius.all(Radius.circular(12)),
    ),
  ),
  filledButtonTheme: FilledButtonThemeData(
    style: FilledButton.styleFrom(minimumSize: _touchTarget),
  ),
  outlinedButtonTheme: OutlinedButtonThemeData(
    style: OutlinedButton.styleFrom(minimumSize: _touchTarget),
  ),
  textButtonTheme: TextButtonThemeData(
    style: TextButton.styleFrom(minimumSize: _touchTarget),
  ),
  navigationBarTheme: const NavigationBarThemeData(
    backgroundColor: Colors.white,
    elevation: 0,
  ),
);

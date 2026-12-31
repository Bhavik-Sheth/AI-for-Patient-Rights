# ArogyaOne app

```
flutter run -d web-server --web-hostname localhost --web-port 5555 --dart-define=AGENT=fake
```

Open http://localhost:5555. Always use port 5555.

Sign-in needs `--dart-define=SUPABASE_URL=…` and `--dart-define=SUPABASE_KEY=…` (the anon key). Never commit them. Without them the app says sign-in is not set up.

A web build that fetches nothing from Google's servers, so it also shows Hindi with no internet: `flutter build web --no-web-resources-cdn`.

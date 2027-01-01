# Handover (1 January 2027)

Scope of the demo: M1, M2, M3 and M7 (Hindi). M4 to M6 were cut.

**The agent loop works from end to end with a scripted model. It has never run with a real one:** nobody had a Sarvam key.

## Where things stand

| Area | State | Last test run |
|---|---|---|
| Backend: M1, M2, M3 with the agent loop | Done, except live checks | All 886 tests pass |
| App (`app/`), English and Hindi | Done | All 297 tests pass, `flutter analyze` is clean |
| Android | Builds and runs | The main story on an emulator, with scripted answers; no real phone yet |
| App against the backend | The main story (held over an unpaid bill) was walked in Chromium in both languages, with scripted answers | By hand, not an automated test |
| Official sources | All 10 files match the manifest on Bhavik's machine | 16 of 16 questions find theirs by full text |

## Do these next

1. **Get a Sarvam key and run the live checks** ([M3 plan](superpowers/plans/2026-12-31-m3-agent-backend.md), Task 8). JSON replies, Hindi and speed are all untried. Nothing else shows whether the model follows the prompt.
2. **Load the sources with the key** and check search with real vectors: `python scripts/load_sources.py`, then `python scripts/eval_search.py`.
3. `python scripts/check_agent_live.py`, then with `--turns`. Compare each quote it prints with the official page.
4. **Open every source link once** and compare the quote with the page ([M2 plan](superpowers/plans/2026-12-31-m2-official-sources.md), Task 7 step 3).
5. **Run the app on a real phone** ([app plan](superpowers/plans/2026-12-31-m3-flutter-app.md), Task 11 step 3).

## Setup

### Backend

Follow the [README](../README.md#quickstart). Use a new, empty database.

`backend/.env` needs, beyond the database and MinIO values:

| Key | For |
|---|---|
| `SARVAM_API_KEY` | Model calls and embeddings. Turn training off in the Sarvam account. |
| `SUPABASE_URL` | Sign-in (ES256 or RS256 signing keys) |
| `ADMIN_USER_IDS` | Who may upload documents |

`backend/scripts/smoke_sarvam.py` checks the model connection. Sarvam tool calling and Hindi have never been tried live.

### Without a key: scripted answers

```bash
cd backend
python scripts/dev_scripted_agent.py   # add --port if 8000 is taken
```

It needs PostgreSQL, but no Sarvam key and no MinIO. It replaces only the calls that would leave for Sarvam, and knows only the main story. Each start drops and makes again one database, `arogyaone_test_scripted`.

### Official sources

The files are not in git.

```bash
cd backend
python scripts/fetch_sources.py        # no database or key needed
python scripts/load_sources.py --check # the same; prints every passage
python scripts/load_sources.py         # needs the database and the Sarvam key
```

- **`nmc-ethics-2002` and `mh-charity-faq` cannot be downloaded again:** both pages contain a visitor counter, so today's page fails its hash check. Bhavik has the original files; copy them into `sources/files/`.
- The two IRDAI files were never fetched and are not in the manifest: save them from a browser.
- **Each source in the manifest must say `in_force`.** Only `true` lets a claim cite it. Before each demo, check whether the 2026 Act is in force: it would repeal the rules the main story rests on.
- A database loaded before this change must be loaded again, or no claim can pass.

### App

```bash
cd app
flutter run -d web-server --web-hostname localhost --web-port 5555 --dart-define=AGENT=fake
```

Needs Flutter 3.50.4 (Dart 3.14.4). Always use port 5555. To use the real backend: `--dart-define=AGENT=http`, plus `API_URL` if it is not `http://localhost:8000/api/v1`. Sign-in also needs `SUPABASE_URL` and `SUPABASE_KEY` (anon key).

On an Android phone or emulator:

```bash
adb reverse tcp:8000 tcp:8000   # the phone's localhost:8000 is then this computer's
flutter run --dart-define=AGENT=http
```

Only debug builds may use plain HTTP. The build uses NDK 30 (`app/android/app/build.gradle.kts`).

## Known gaps

- **The claim check relies on a model.** Code checks that the source is stored, in force and fits the case, and that the quote is real. Whether the quote supports the statement is the model's judgement. As a backstop, code removes uncited texts that use words such as "right to", "entitled" or "within 24 hours"; other wordings depend on the model.
- **The model can misread a fixed choice,** such as the kind of hospital, and then it is not asked. Names, places, times and amounts are saved only if the user wrote them.
- **Redaction still misses some names:** ones typed in lower case or in a sentence it does not know, and an address with no label. The consent text says a typed name may still be sent.
- An amount in words ("1.5 lakh") stays blank in the complaint.
- App: saved cases are not tied to an account. After signing out without removing them, the next account on the device can upload them.
- App: nothing starts a second case.
- Case files have no delete route and no limit per account.
- There is no daily cap on total agent calls.

## Not checked

- Voice input and read aloud by ear, share, calling a number, the camera: anything on a real phone.
- A timer notice can be up to an hour late: Android does not allow exact alarms by default.
- The mic consent and escalation-link changes, in a browser.
- The uncited-statement backstop and redaction against real messages: all examples so far are made up.
- Photos of a case and sign-in, in the browser walk.
- Hindi wording: no native speaker has read it. See [hindi-review](hindi-review.md).

## Before real users

- Decide the desk card's fixed line that the bill is still owed. It may be wrong for free treatment or cashless schemes.
- No verified contact for the Mumbai grievance cell. Some demo rights have no official source.
- Cloud Run: run uvicorn with `--proxy-headers` and `--forwarded-allow-ips` set to the proxy's address, **not** `*`, or rate limits can be bypassed. Set `CORS_ORIGINS`.
- `seed_prompts.py` skips a database that already has an active prompt, so prompt changes need updating there by hand.
- `frontend/` is the legacy React app and is not connected. Its "Mark as Done" button also breaks on steps with no time limit.

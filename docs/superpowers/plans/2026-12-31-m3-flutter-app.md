# M3 Flutter App Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A Flutter app, run in a browser for now, where a guest describes the problem, answers a few questions, sees the quoted right and plan, shows a desk card, logs replies, starts a timer and shares a complaint.

**Architecture:** The case lives in the app as one `CaseFile`, encrypted on the device. One `AgentApi` interface has a fake (recorded streams) and a real HTTP version. A pure function applies stream events to the case, and screens only draw the case. Voice, read-aloud and notifications sit behind small interfaces, because browsers and Android differ.

**Tech Stack:** Flutter 3.50.4 (Dart 3.14.4), web first, Android later.

**Spec:** [PRD](../../PRD.md) AG-1, AG-5, AG-6, RT-3 to RT-7, CA-1, CA-3 to CA-5, Q-2, Q-6, Q-7; [user-journeys.md](../../user-journeys.md) screens H, S1, S2, S3, C1, C4, E.
**API contract:** the "API contract" section of [2026-12-31-m3-agent-backend.md](2026-12-31-m3-agent-backend.md). Do not copy or change it here.

## Global Constraints

- Every task except 10 is checked with no key, no backend, no phone and no user action.
- Bottom tabs: Home, Case, Get help, Insurance. An Emergency button is on every screen. No sign-up before the answer, desk card or emergency screen.
- The app states no right or deadline of its own. It shows only `claim`s from the stream, each with quote, link and checked date.
- Nothing is sent, called, opened or timed without a tap, and each approval goes on the timeline.
- Answers say "Written by AI. Information, not legal advice." The app never asks for OTPs, passwords or card numbers.
- With the fake, a "Sample data" banner shows on every screen, and fake quotes read "SAMPLE TEXT, not the official wording", so a recording cannot pass it off as real.
- Work in a worktree on branch `m3-app`; all files are under `app/`. Commits carry the user's authorship only: no AI attribution lines.

## Packages (checked on pub.dev, 2026-12-31; all list web and Android)

| Package | Version | Use | In a browser |
|---|---|---|---|
| go_router | ^18.2.1 | Navigation | Works |
| http | ^1.7.0 | API and streaming | Uses fetch, so lines arrive as they are sent |
| hive_ce, hive_ce_flutter | ^2.28.2, ^2.8.0 | Encrypted case and photos | IndexedDB |
| flutter_secure_storage | ^11.2.0 | Encryption key | Experimental, needs localhost or HTTPS; made-up data only |
| speech_to_text | ^7.5.0 | Voice in | Chrome and Edge; sends audio to the browser maker's service. Otherwise typing |
| flutter_tts | ^4.2.5 | Read aloud | Browser voices; hide the button if there is no voice for the language |
| flutter_local_notifications, timezone | ^23.2.0, ^0.11.2 | Timers | **Cannot schedule** (`zonedSchedule` throws); see Task 7 |
| image_picker | ^1.2.4 | Evidence photo | File chooser |
| share_plus, url_launcher | ^13.3.1, ^6.3.3 | Share, call, links | Needs browser support; always offer Copy too |
| supabase_flutter | ^2.18.6 | Sign-in | Redirect flow |
| uuid | latest | IDs | Works |

State uses Flutter's own `ChangeNotifier`. Riverpod is left out: its current release does not list web support.

## Run and check

```
flutter run -d web-server --web-hostname localhost --web-port 5555 --dart-define=AGENT=fake
```

Open `http://localhost:5555`. Always use port 5555: saved data and the backend's CORS list depend on it. `-d chrome` starts with an empty profile each time, so it cannot test saved data. Turn on `SemanticsBinding.instance.ensureSemantics()` for web, so browser tools can read and tap the screen. "Check" steps below use a 390 x 844 window.

## Order

1, then **2 and 3 in parallel**, then 4. **Then 5, 6, 7, 8 and 9 in parallel**: each owns its own folder, and Task 1 already created the routes. Then 10; 11 when the user is back with the phone. After Task 1 there is something to see; after Task 5 the lead story can be shown on screen with sample data.

---

### Task 1: App shell and emergency screen (CA-5)

**Files:** Create `app/` with `flutter create --platforms=web,android --org in.arogyaone --project-name arogyaone app`; `lib/{main,app,router,theme}.dart`, `lib/l10n/app_en.arb`, `lib/features/home/home_screen.dart`, `lib/features/emergency/{emergency_screen,helplines}.dart`, one placeholder screen per route. Test `test/shell_test.dart`.

**Interfaces:**
- Routes: `/`, `/case`, `/help`, `/insurance`, `/emergency`, `/intake`, `/situation`, `/desk-card/:id`, `/draft/:id`, `/ladder`, `/account`.
- `Helpline(id, name, number, note, sourceUrl, checkedOn)`; IDs are the contract's `helpline_ids`. The list is Dart code, so it needs no loading.
- `AppScaffold` with the Emergency button, used by every screen.

- [ ] **Step 1: Failing tests:** the Emergency button is on every route and opens the screen in one tap; 112 and 108 are listed first; each helpline has a source and date; large text (scale 2.0) does not overflow at 390 x 844; tapping a number calls the launcher with `tel:`.
- [ ] **Step 2: Implement.** Take colours from `frontend/tailwind.config.js` (background `#fff8f5`, primary `#8f4e00`, action `#ff9933`, error `#ba1a1a`); flat cards, 48 px touch targets, no soft double shadows. Home: "What is happening?" as the main button, then the three doors. "Get help" and "Insurance" say what is coming, in one line. Leave out "I brought someone in" (after the demo).
- [ ] **Step 3:** Open each helpline's official page and record its URL and today's date. Leave out any number not found on an official page. Do not copy rights text from the old React app; its sources are unchecked.
- [ ] **Step 4: Check** in the browser, commit `feat: add app shell and emergency screen`.

### Task 2: Contract models, stream reader and fake

**Files:** Create `lib/data/{models,events,agent_api,http_agent_api,fake_agent_api,apply_event}.dart`, `assets/fake/{discharge_1,discharge_2,unconfirmed,model_down,cut_off}.ndjson`. Test `test/data/*_test.dart`.

**Interfaces:**
- `abstract class AgentApi { Stream<AgentEvent> send(AgentRequest request); }`. Failures are `AgentFailure(kind)`: `offline`, `rateLimited(retryAfter)`, `consentRequired`, `cutOff`, `server`.
- `CaseFile applyEvent(CaseFile file, AgentEvent event)`: pure. `CaseFile` keeps unknown top-level fields through JSON.
- `createAgentApi()` reads `--dart-define=AGENT=fake|http` (default `fake`) and `API_URL` (default `http://localhost:8000/api/v1`).

- [ ] **Step 1: Failing tests:** a line split across two network chunks, and a Hindi character split across chunks, are read correctly; unknown event types are skipped; a stream without `done` gives `cutOff` but keeps earlier events; each error status maps to its failure; `claims_removed` also removes cards, drafts and timer offers citing the claim; `facts` never overwrites a field with null; the same `claim` ID twice gives one claim.
- [ ] **Step 2: Implement.** The fake plays lines with short delays: first message gives `discharge_1` (questions), filled facts give `discharge_2`, any other situation gives `unconfirmed`.
- [ ] **Step 3:** Run `flutter test`, commit `feat: add agent client and fake`.

### Task 3: Encrypted local store (Q-2, CA-3)

**Files:** Create `lib/data/case_store.dart`. Test `test/data/case_store_test.dart`.

**Interfaces:** `CaseStore`: `open()`, `CaseFile? current()`, `save(CaseFile)`, `List<CaseSummary> list()`, `Future<String> savePhoto(Uint8List)`, `photo(id)`, `getSetting`, `setSetting`, `clear()`.

- [ ] **Step 1: Failing tests:** save, close, reopen gives the same case; the raw file on disk does not contain the patient's name; an unreadable key or box starts empty and says so instead of crashing; photos over 10 MB are refused.
- [ ] **Step 2: Implement** with a Hive AES box and its key in secure storage. **Check:** save in the browser, reload, still there. Commit `feat: store the case encrypted on the device`.

### Task 4: Case controller

**Files:** Create `lib/data/case_controller.dart`. Modify `lib/main.dart`. Test `test/data/case_controller_test.dart`.

**Interfaces:** `CaseController extends ChangeNotifier`: `file`, `stage`, `questions`, `unconfirmed`, `failure`; `send(String text)`, `answer(Map<String, String> facts)`, `addEvent(TimelineEvent)`, `approve(AgentAction)`, `newCase()`, `cancel()`. Reached with `CaseScope.of(context)`.

- [ ] **Step 1: Failing tests:** a turn's result is saved after each event, so a cut-off keeps what arrived; a follow-up sends facts, claims and the last 20 messages; `answer` sends no repeated question; a second `send` during a turn is refused; `approve` adds an `approval` event; offline keeps the typed text and the saved case.
- [ ] **Step 2: Implement**, run, commit `feat: add case controller`.

### Task 5: Intake and situation (S1, S2; AG-1, AG-4, AG-6)

**Files:** Create `lib/features/intake/`, `lib/features/situation/`. Test `test/features/situation_test.dart`.

- [ ] **Step 1: Failing tests,** using the fake: the lead story from Home to quoted right in at most 7 taps after the typed message; a claim shows quote, section, link and checked date; `unconfirmed` shows "I could not confirm this" with a helpline to tap; `error` shows the saved plan and helplines and no new advice; `step_limit` says the answer is partial; consent is asked once, and refusing leaves emergency and saved items usable.
- [ ] **Step 2: Implement.**
  - Intake: text box, mic slot, four quick buttons (held over a bill, emergency refused, records refused, overcharged). Questions are one form with large option buttons, each with "I don't know".
  - Consent sheet before the first send: text goes to an AI provider (Sarvam); names, phone and policy numbers on file are removed first; a name typed freely may still be sent.
  - Situation order: right with quote, "Show at the desk", plan by now / today / this week, timer offers, draft, ladder, follow-up box, "How I worked this out" (agent steps). State is shown and can be changed.
- [ ] **Step 3: Check** the full story in the browser, commit `feat: add intake and situation screens`.

### Task 6: Desk card with read-aloud (S3, RT-3)

**Files:** Create `lib/features/desk_card/`, `lib/platform/read_aloud.dart`. Test `test/features/desk_card_test.dart`.

**Interfaces:** `ReadAloud`: `Future<bool> supports(String lang)`, `speak(String text, String lang)`, `stop()`.

- [ ] **Step 1: Failing tests:** opens from the store with an `AgentApi` that always fails; language switch keeps the screen and hides Hindi when `hi` is null; quote and source are visible; leaving stops the voice; text scales to fill without overflow, in English and Hindi.
- [ ] **Step 2: Implement** full screen, high contrast, very large text. **Check:** opens in under a second with no backend running, and Hindi letters show correctly (Flutter web fetches that font online the first time; Android has its own). Commit `feat: add desk card`.

### Task 7: Timeline and timers (C1, RT-4, RT-5)

**Files:** Create `lib/features/case/`, `lib/platform/notifier.dart`, `lib/data/timers.dart`. Test `test/features/case_test.dart`, `test/data/timers_test.dart`.

**Interfaces:** `Notifier`: `Future<bool> requestPermission()`, `schedule(id, DateTime due, title, body)`, `cancel(id)`. The web version shows a browser notification from a running timer, only while the tab is open. The Android version uses `zonedSchedule`.

- [ ] **Step 1: Failing tests** with a fake clock: a staff reply appears with name and time; a photo event shows its picture; a timer never starts without a start time the user entered, and "I don't know" starts none and says whom to ask; due time is start plus hours; a timer that ran out while the app was closed shows as passed on opening; when it fires, the timeline gets an entry and the next ladder step is offered; permission is asked only from the "Start timer" tap; a refused permission still leaves the in-app countdown.
- [ ] **Step 2: Implement.** The Case tab shows facts (editable, CA-1), timers, timeline and documents. Changing a fact offers "Update my plan". **Check** with a one-minute timer in the browser. Commit `feat: add timeline and timers`.

### Task 8: Draft, ladder and voice (C4, RT-6, RT-7, AG-1)

**Files:** Create `lib/features/draft/`, `lib/features/ladder/`, `lib/platform/voice_input.dart`. Modify the mic slot in `lib/features/intake/`. Test `test/features/{draft,voice}_test.dart`.

**Interfaces:** `VoiceInput`: `Future<bool> available()`, `Stream<String> listen(String lang)`, `stop()`.

- [ ] **Step 1: Failing tests:** edits to a draft are saved and survive a new `draft` event (the user is asked before replacing); `[blank]` parts are highlighted and warned about before sharing; Share, Copy and Download (`.txt`) each add an `approval` event; each rung shows who, how and when to move up, and says when no verified number is on file; no microphone means the mic button is hidden and typing works; speech fills the text box and is never sent by itself.
- [ ] **Step 2: Implement. Check** Share falling back to Copy in the browser; microphone speech itself needs a person, so leave it for Task 11. Commit `feat: add draft, ladder and voice input`.

### Task 9: Sign-in and saving to an account (CA-4)

**Files:** Create `lib/data/{auth_service,sync_service}.dart`, `lib/features/account/`. Test `test/data/sync_service_test.dart`.

**Interfaces:** `AuthService`: `Stream<String?> token`, `signInWithGoogle()`, `signOut()`; Supabase version when `SUPABASE_URL` and `SUPABASE_KEY` are defined, otherwise a fake. `SyncService.push()`, `pull()` use the contract's case-file calls, then upload photos.

- [ ] **Step 1: Failing tests** with a fake HTTP client: sign-in pushes the guest case with the same ID and nothing is missing afterwards; a failed push keeps the local case and retries later; a photo that fails to upload stays local; 409 asks which copy to keep and never overwrites silently; sign-out asks before removing the local copy; without Supabase settings the account screen says sign-in is not set up.
- [ ] **Step 2: Implement.** Sign-in is offered only from the Case tab. On web, `signInWithOAuth` returns to `http://localhost:5555`. Commit `feat: save a guest case to an account`.

**Not checkable yet:** real Google sign-in needs a Supabase project, a Google client, and this address in Supabase's redirect list.

### Task 10: Against the real backend, in the browser

Needs backend Tasks 1 to 7 merged. No key.

- [ ] **Step 1:** Start `backend/scripts/dev_scripted_agent.py` and run the app with `--dart-define=AGENT=http`. Run the lead story: lines appear one by one, not all at the end; no CORS error.
- [ ] **Step 2:** Stop the backend: saved plan, desk card and emergency still open; sending says it is offline. Trigger 429: the wait time is shown.
- [ ] **Step 3:** Save a screenshot of each screen at 390 x 844 for the user to review. Run `flutter analyze`, `flutter test`, `flutter build web`. Commit `test: verify app against backend`.
- [ ] **Step 4 (needs the Sarvam key and M2 sources):** the five RT-1 situations on screen, with real quotes and links.

### Task 11: Android phone (LATER, needs the user)

Needs the phone connected with USB debugging accepted.

- [ ] **Step 1:** `android/app/build.gradle.kts`: `compileSdk = 37`, core library desugaring (`desugar_jdk_libs:2.1.4`), Android Gradle plugin 9.1.1 or later. Manifest: `INTERNET`, `RECORD_AUDIO`, `POST_NOTIFICATIONS`, `RECEIVE_BOOT_COMPLETED`, `SCHEDULE_EXACT_ALARM`, the scheduled-notification receivers, `<queries>` for speech, read-aloud and `tel:`, and `android:allowBackup="false"`. Allow plain HTTP in debug builds only.
- [ ] **Step 2:** Run with `adb reverse tcp:8000 tcp:8000`, so `localhost:8000` works on the phone.
- [ ] **Step 3: Check on the phone what a browser cannot show:** a timer fires with the app closed (RT-5); emergency screen on a first launch in flight mode (CA-5); desk card offline in under a second; voice in and read-aloud in English and Hindi; calling, sharing and camera. Commit `feat: support Android`.

**The app part of M3 is done when** Task 10 step 4 passes. RT-5 and CA-5 stay open until Task 11.

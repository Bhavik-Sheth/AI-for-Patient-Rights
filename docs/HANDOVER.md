# Handover (31 December 2026)

Scope of the demo: M1, M2, M3 and M7 (Hindi). M4 to M6 were cut.

**The code on `main` was not tested or run after the final merge.** Run the backend and app tests first.

## Where things stand

| Area | State | Last test run, before merging |
|---|---|---|
| M1 secure backend | Done | 394 passed; after one later redaction fix, only the 179 redaction tests |
| M2 official sources and search | Loader, search and corrected seeds done; never loaded and checked end to end (plan Task 7) | 408 passed; 139 affected tests after the last fix |
| M3 app (`app/`) | Screens done against a recorded fake agent | 264 passed, before Hindi |
| M7 Hindi | App done against the fake agent | 295 passed |
| M3 backend: contract, claim checks, desk card, ladder, timers, `POST /agent`, case saving | Done | 476 passed (routes branch); 306 affected tests (claim checks) |
| M3 backend: **the agent loop** | **Not on `main`** | never run as a whole |

**`POST /api/v1/agent` on `main` is a stub: it returns no answer.** The app works only with the fake agent, which is its default.

## Do these next

1. **Finish the agent loop** (plan Task 6). Unfinished, unreviewed work is on branch `m3-agent-loop-wip`, with tests in `backend/tests/test_agent_loop.py`. Plan: [m3-agent-backend](superpowers/plans/2026-12-31-m3-agent-backend.md). It must also:
   - close the gaps under "Known gaps on `main`" below (the branch touches these files, but nothing there is verified);
   - run every model-written text through the claim check, and pass the request's names to every model call;
   - write server text in Hindi when `language=hi`; the draft templates in `agent/outputs.py` are English only.
2. **Scripted backend** (Task 7), to try the app against the backend without a model key. Not started.
3. **Script to download the sources** (`backend/scripts/fetch_sources.py`). Not started.
4. **Load the sources and check search** ([M2 plan](superpowers/plans/2026-12-31-m2-official-sources.md), Task 7).
5. **Run the app against the real backend** ([app plan](superpowers/plans/2026-12-31-m3-flutter-app.md), Task 10), then on a phone (Task 11).
6. **Review and demo run.** No review of the whole merged code has been done, and the app's integration and Hindi commits were not reviewed.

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

### Official sources

The downloaded files are not in git. Ask Bhavik for them, or download each from its `url` in `backend/sources/manifest.json`, and save it as `backend/sources/files/<file>` (the `file` value). The loader checks each `sha256`, so a re-downloaded web page may not match.

```bash
cd backend
python scripts/load_sources.py --check   # no database or key needed
python scripts/load_sources.py
```

The two IRDAI files were never fetched: save them from a browser.

### App

```bash
cd app
flutter run -d web-server --web-hostname localhost --web-port 5555 --dart-define=AGENT=fake
```

Always use port 5555. To use the real backend: `--dart-define=AGENT=http`, plus `API_URL` if it is not `http://localhost:8000/api/v1`. Sign-in also needs `SUPABASE_URL` and `SUPABASE_KEY` (anon key).

## Known gaps on `main`

- Nothing sets `chunks.in_force`, so the claim check would reject every claim.
- A guest can stall the server by sending very many names, because redaction builds a pattern for each name part. It matters once the loop calls a model.
- `routers/agent.py`: the database session is closed before the streamed turn runs.
- Redaction does not catch free-typed names, PAN, landlines, addresses, dates of birth or admission numbers.
- App: saved cases are not tied to an account. After signing out without removing them, the next account on the device can upload them.
- App: nothing starts a second case.
- Case files have no delete route and no limit per account.
- There is no daily cap on total agent calls.

## Not checked

- Voice input, read aloud, timer expiry, notifications, share and download, anything on a phone.
- The mic consent and escalation-link changes, in a browser.
- Android build: likely to fail until Task 11 (desugaring, compileSdk 37, permissions).
- Hindi wording: no native speaker has read it. See [hindi-review](hindi-review.md).

## Before real users

- Decide the desk card's fixed line that the bill is still owed. It may be wrong for free treatment or cashless schemes.
- No verified contact for the Mumbai grievance cell. Some demo rights have no official source.
- Cloud Run: run uvicorn with `--proxy-headers` and `--forwarded-allow-ips` set to the proxy's address, **not** `*`, or rate limits can be bypassed. Set `CORS_ORIGINS`.
- `seed_prompts.py` skips a database that already has an active prompt, so prompt changes need updating there by hand.
- `frontend/` is the legacy React app and is not connected. Its "Mark as Done" button also breaks on steps with no time limit.

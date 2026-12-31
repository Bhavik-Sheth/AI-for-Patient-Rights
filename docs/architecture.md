# ArogyaOne: Architecture plan

Companion to [Solution.md](Solution.md) and [user-journeys.md](user-journeys.md). Status: ready for development, 2026-12-31; start with section 12. Based on reading the current backend code; the app has not been run end to end.

## 1. What it must do

| Need | Target (proposed) |
|---|---|
| Emergency numbers, saved plan and desk card | Work with no internet, open in under a second |
| Agent reply | First response under 5 seconds; full plan streamed as it is built |
| Rights, deadlines, eligibility | Quoted from a retrieved official source, or not stated |
| Patient data | Seen only by people on the case; deletable |
| Scale | Tens of users for the demo; one server is enough |

## 2. Main choice: what to do with the backend

| Option | For | Against |
|---|---|---|
| **A. Keep FastAPI as one service, simplify its stores (chosen, 2026-12-29)** | Reuses cases, drafts, templates, search pipeline | Known gaps must be fixed first |
| B. Keep it exactly as it is | No migration work | Five services to run (API, Postgres, Redis, MinIO, Qdrant) for a demo |
| C. Replace with Supabase or Firebase | Sign-in, storage and access rules included | Throws away working Python; search pipeline still needs a server |

Under A: **Postgres with pgvector** holds everything including search vectors, **an S3-style store** (MinIO locally, Supabase Storage when hosted) holds files, and Qdrant and Redis go. Postgres already does the keyword search and stores wiki vectors. The cost is rewriting the three files that call Qdrant (indexer, coarse retriever, triple path). Redis only caches enforcement pathways today.

## 3. Components

```mermaid
flowchart TD
    subgraph Phone["Flutter app"]
        UI["Screens"]
        LOCAL["Encrypted local store: guest case, saved plan, offline queue"]
        OCR["On-device text reading"]
        TIMER["Local notifications"]
    end
    subgraph Server["FastAPI service"]
        AGENT["Case agent"]
        CASES["Cases and sharing"]
        DOCS["Documents"]
        SEARCH["Source search"]
        MATCH["Help and eligibility"]
        DRAFT["Drafts and actions"]
    end
    EXT["DigiLocker, ABDM, portals"]
    PG[("Postgres + pgvector")]
    S3[("File store")]
    LLM["Model provider"]
    AUTH["Sign-in provider"]

    UI --> AGENT & CASES & DOCS
    UI --> AUTH
    AGENT --> SEARCH & MATCH & DRAFT & DOCS & CASES
    AGENT --> LLM
    SEARCH & MATCH & CASES --> PG
    DOCS --> S3
    DOCS --> EXT
    DRAFT --> EXT
```

## 4. The case agent

One agent works each case in a loop: understand, gather what is missing, look up sources, plan, act, follow up. There are no fixed guides.

| Tool it can call | Does | Needs the user's OK |
|---|---|---|
| `ask_user` | Asks for a missing fact | |
| `search_sources` | Searches laws, rules, circulars, scheme guidelines and past case studies | |
| `read_history` | Reads the patient's medical history, finances and saved policies | Yes, once per case |
| `read_document` | Reads a bill, policy or letter | If the file leaves the phone |
| `get_digilocker_document` | Fetches a document | Yes, each document |
| `check_eligibility` | Tests the case against retrieved scheme rules | |
| `find_help` | Finds hospitals, blood banks, funds, NGOs, medicine stores, contacts and opted-in donors | |
| `draft` | Writes a complaint, appeal or request | |
| `send_or_file` | Email, share, call, portal hand-off | Always |
| `set_timer`, `update_case` | Records facts, deadlines and next steps | |

**Keeping it honest**

- A right, deadline or eligibility answer carries the quoted passage and a link. A second model call checks that the passage supports it.
- No supporting passage means "I could not confirm this", with a helpline.
- Text inside documents and web pages is treated as information, never as instructions.
- Each turn has a step limit, and every tool call is logged on the case.

**Sources:** official texts and past case studies (published judgments and orders, or anonymised cases shared with consent) are collected, split, indexed and dated. The existing search pipeline (hybrid search and corrective retrieval) does this work. A case study shows how a matter went; a right or deadline is still quoted from the law itself. Help sources, contacts and donors are database rows with a source and date.

**Proactive suggestions:** after each change to a case, the agent checks for schemes, rights and deadlines the family has not asked about, and shows them on Home.

**The model:** Sarvam 105B [documents tool calling](https://docs.sarvam.ai/api-reference/chat/chat-completions); not tested.

### Integrations (checked 2026-12-29)

| System | Finding | Plan |
|---|---|---|
| [DigiLocker](https://www.digilocker.gov.in/web/partners/requesters) | OAuth 2.0 and OpenID Connect. Requesters are organisations; PAN, GST and incorporation papers are [listed](https://www.digilocker.gov.in/web/partners/partner-faq) | Pitch as planned; simulate in the demo |
| [ABDM](https://sandbox.nha.gov.in/) | Developer sandbox for health record exchange; production access for this app unknown | Apply to the sandbox |
| NHCX | Claims exchange between payers and providers | Not for the first version |
| [Bima Bharosa](https://bimabharosa.irdai.gov.in/), [Ombudsman](https://www.cioins.co.in/) | Website filing; no API found | Agent prepares, user submits |
| e-Jagriti (consumer complaints) | Could not be read | Same hand-off |
| e-RaktKosh, myScheme, PM-JAY hospital list, Jan Aushadhi | No API confirmed | Link, or load official lists |
| [API Setu](https://apisetu.gov.in/) | Government API marketplace | Look for scheme and hospital APIs |

DigiLocker documents confirmed: Aadhaar and driving licence. Health insurance policy, ration card, income certificate and ABHA are not confirmed.

## 5. Data

| Table | Holds | Today |
|---|---|---|
| user_profiles | Language, state | Exists |
| cases | Hospital type, state, situation, status | Exists; add patient details |
| case_timeline_events | Notes, staff names, replies | Exists |
| case_attachments | Files | Exists; add extracted fields and "confirmed by user" |
| complaint_drafts, templates | Complaints and appeals | Exists |
| case_members, share_links | Who can see a case | New |
| policies | Cover details and clauses | New |
| claims, claim_events | Stage, amounts, reason | New |
| timers | Start time, limit, source rule | New |
| tasks | Family task board | New |
| medical_records | The patient's history, with consent | New |
| donors, donor_requests | Opted-in blood donors and their replies | New |

Also new: agent steps (tool calls, sources cited, approvals) and help sources. Legal texts and their chunks already have tables.

## 6. Main API

| Call | Purpose |
|---|---|
| `POST /cases/{id}/agent` | Message or file in; steps, cited answer and proposed actions streamed out |
| `POST /actions/{id}/approve` | The user approves a send, filing or fetch |
| `POST /cases`, `GET /cases/{id}`, `POST /cases/{id}/events` | Case and timeline |
| `POST /cases/{id}/documents`, `POST /documents/{id}/extract` | Upload and read |
| `POST /cases/{id}/policies`, `POST /policies/{id}/coverage-check` | Insurance |
| `POST /cases/{id}/claims`, `POST /claims/{id}/timers` | Claim tracking |
| `POST /matches` | Needs in; sources with likely, maybe or unlikely out |
| `GET`, `POST`, `DELETE /medical-records` | The user's own history |
| `POST /donors`, `POST /donor-requests` | Opt in; ask matching donors |
| `POST /cases/{id}/drafts` | Draft from the case |
| `POST /cases/{id}/share-links`, `DELETE /share-links/{id}` | Invite and withdraw |

## 7. Two flows

**Discharge held over a bill**

1. The family says what happened; the agent asks the hospital type and state.
2. It searches the sources, finds the rule, and a check confirms the passage supports the answer.
3. It replies with the right, the quote, next steps and a desk card, which is saved on the phone.
4. It drafts the grievance, asks to send it, starts the timer and escalates if no reply comes.

**Policy photo to summary**

1. A photo is read on the phone, except as section 14 says; a PDF is read on the server.
2. The model turns the text into fields, each with the line it came from.
3. The user corrects and confirms. Only confirmed fields are used.

Timers run as local notifications, so no push service is needed for the demo. The server keeps the start time so family members see the same clock.

## 8. Privacy and security

**Fix before any real patient data** (found in the current code):

| Problem | Where |
|---|---|
| Login tokens are decoded without checking the signature, so anyone can pose as any user | `dependencies.py` |
| Attachment and export routes have no sign-in or ownership check | `routers/attachments.py`, `routers/export.py` |
| Ingestion and wiki review routes allow anonymous callers | `routers/ingestion.py`, `routers/wiki.py` |
| Every SQL statement is logged, which would include patient details | `database.py` (`echo=True`) |
| Cross-origin access allows any origin with credentials | `main.py` |
| Failed embeddings are saved as zero vectors | `services/ingestion/embedder.py` |

**Design rules**

- Guest cases stay on the phone. For guest intake the server keeps nothing.
- Share links are read-only, limited to one case, expire and can be withdrawn.
- The model provider receives case text. Remove names, phone and policy numbers first, say so in the app, and ask consent. Images sent for reading cannot be cleaned this way (section 14). The current providers must not be used with real patient data; see [model-provider.md](model-provider.md).
- Files and the database are encrypted and hosted in an Indian region.
- "Delete my data" removes rows and files, including medical history and donor sign-up.
- Medical history and finances are used only with consent, for that user's own case.
- Donors are never listed publicly; contact details are shared only when a donor agrees. No payment for blood.

## 9. Languages

The agent answers in the user's language (English, Hindi or Marathi). Current keyword search is English only, so it searches in English and quotes the source in its original language with an explanation. Read-aloud and voice input use the phone's own features.

## 10. When things fail

| Failure | What happens |
|---|---|
| No internet | Emergency screen and saved plan work; uploads wait in a queue |
| Model down | Saved plan, helplines and plain draft templates; no new advice |
| Unreadable document | Enter the fields by hand |
| No matching source | Say so; show scheme helplines |
| Source older than its check date | Show "last checked" clearly |

## 11. Other gaps to close

- No legal documents are in the repository. The agent depends on them, so collecting them comes early.
- The Dockerfile does not install the system libraries PDF export needs.
- The follow-up chat does not send earlier messages.

## 12. Build order

| Step | Contents | Done when |
|---|---|---|
| 1 | Security fixes; search vectors move to pgvector; Qdrant and Redis removed; backend runs end to end | A second user cannot read the first user's case or files, and search works with only Postgres |
| 2 | Collect and index official sources and first case studies | Search returns the right passage for 20 test questions |
| 3 | Agent with tools, app shell, cited answers, emergency screen | It handles the four demo situations and one it has not seen, with correct quotes |
| 4 | Documents, policy reading, claim timers | Journey 2 runs from a policy photo to an escalation draft |
| 5 | Help finding and eligibility with a small Mumbai directory | Journey 1 continues into help sources |
| 6 | Appeals, portal hand-off, simulated DigiLocker | Journey 3 runs on a sample letter |
| 7 | Hindi | The demo journey runs in Hindi |

Journeys 4 (family tasks) and 5 (bystander) follow the demo, then Marathi, sharing, medical history and the donor network.

### Step 1 in detail

**Set up first (needs your own accounts):** a Supabase project in Mumbai, a Sarvam API key with training turned off, and a Google sign-in client. Local work uses Docker Compose with Postgres and MinIO; keep keys in `backend/.env`, out of git.

| # | Task | Files |
|---|---|---|
| 1 | Run the current backend locally and note what fails | `docker-compose.yml`, `requirements.txt` |
| 2 | Verify Supabase tokens, replacing Clerk (the old React app will stop signing in) | `dependencies.py`, `config.py` |
| 3 | Require sign-in and ownership on attachments, export, ingestion and wiki review. Add the missing ownership check on drafts, enforcement and suggested actions, where a signed-in user can reach another user's case by its ID | `routers/`, `services/` |
| 4 | Stop SQL logging, limit cross-origin access, fail instead of saving zero vectors | `database.py`, `main.py`, `embedder.py` |
| 5 | Move chunk vectors to pgvector at 768 dimensions, with a migration | `indexer`, `coarse_retriever`, `triple_path`, `models/db` |
| 6 | Switch to Sarvam for chat and embeddings; remove the reranker | `llm_service.py`, `embedder.py`, `config.py` |
| 7 | Remove Qdrant and Redis | Compose, requirements, `enforcement_service.py`, `template_service.py` |
| 8 | Strip names, phone and policy numbers before model calls | `llm_service.py` |
| 9 | Add the system libraries PDF export needs | `Dockerfile` |

Done when a second user cannot read the first user's case or files, and search works with only Postgres. Write those two checks as tests first.

## 13. To check or decide

| Item | Why it matters |
|---|---|
| Reading Hindi and Marathi documents: decided (section 14), not yet tested | On iPhone the photo leaves the phone |
| Sign-in and hosting: decided (section 14), not yet set up | Supabase's terms on health data must be cleared before real data |
| Model provider: Sarvam chosen for the demo ([details](model-provider.md)), not yet tested | Written terms before real data, and who reviews model advice |
| Donor network: how donors are recruited and verified | A false or unwilling donor is a safety problem |
| Medical history from ABHA | Access for this app is not confirmed; uploads work without it |

**Revisit if it grows:** a separate vector store once search over Postgres is slow, server push for timers, an admin tool for content, and a queue for document reading.

## 14. Reading documents, sign-in and hosting (checked 2026-12-29)

### Reading Hindi and Marathi

Chosen on 2026-12-29: photos are read on the phone, except Hindi and Marathi on iPhone, which go to Sarvam with consent. A Mac is available for the iPhone build.

| Case | Read by |
|---|---|
| Printed photo, Android | On the phone, with [Google ML Kit](https://developers.google.com/ml-kit/vision/text-recognition/v2/languages) |
| Printed English photo, iPhone | On the phone, with Google ML Kit |
| Printed Hindi or Marathi photo, iPhone | [Sarvam Document AI](https://www.sarvam.ai/products/document-ai) on the server, after the user agrees |
| Handwriting or a poor result | [Sarvam Document AI](https://www.sarvam.ai/products/document-ai) on the server, after the user agrees |
| PDF with text | The server itself |
| Scanned PDF | Sarvam Document AI |

**Rule:** all app code is Flutter. A package may use Swift inside, but we write none.

- **Android:** the plugin [google_mlkit_text_recognition](https://pub.dev/packages/google_mlkit_text_recognition) reads Devanagari. It is not maintained by Google. Bundle the model (about 4 MB per architecture) so it works offline.
- **iPhone:** that plugin reads Latin letters only. Before taking a photo, the user picks the document's language.
- **Consent:** for Hindi or Marathi on iPhone, say that the whole photo, including names and policy numbers, goes to Sarvam. These cannot be removed from an image first.
- **If the user says no, or is offline:** they type the details in.
- ML Kit keeps images on the phone but sends usage metrics to Google, which users must be told.
- Test first: ten sample bills, policies and rejection letters in English, Hindi and Marathi, on Android and through Sarvam.

### What iPhone support needs

- **A Mac with Xcode** to build and install the app. Windows alone is not enough.
- A free Apple account installs on your own iPhone, but the app [expires after 7 days](https://developer.apple.com/support/compare-memberships/). Reinstall before a demo.
- TestFlight or the App Store needs the [$99 a year programme](https://developer.apple.com/programs/).
- The App Store also requires a [privacy-friendly sign-in option](https://developer.apple.com/app-store/review/guidelines/) next to Google (guideline 4.8), so add Sign in with Apple before release.

### Sign-in

**Chosen on 2026-12-29: Supabase Auth in Mumbai, with Google sign-in for the demo.** Guests, desk cards and share links still need no sign-in.

| Option | Verdict |
|---|---|
| Supabase Auth | Has a [Mumbai region](https://supabase.com/docs/guides/platform/regions), a [Flutter library](https://supabase.com/docs/reference/dart/introduction) and a free tier of 50,000 monthly users |
| Clerk (current) | Flutter library is a [community beta](https://pub.dev/packages/clerk_flutter); text-message codes are not on the free plan |
| Firebase Authentication | [Processes data only in the US](https://firebase.google.com/support/privacy) |
| Own phone OTP | Domestic SMS in India needs [company and sender registration](https://www.twilio.com/en-us/guidelines/in/sms) |

- The backend checks each token against Supabase's public keys. This also fixes the unverified-token problem, so build step 1 does it once, for Supabase.
- The old React app signs in with Clerk and would stop working against the backend.
- Free projects [pause after a week without activity](https://supabase.com/pricing); wake it before a demo.
- Email codes need our own mail server; the built-in sender only reaches pre-approved addresses.
- Phone OTP comes later.

**DigiLocker sign-in (the pitch).** Supabase accepts a [custom OpenID Connect provider](https://supabase.com/docs/guides/auth/custom-oauth-providers), so DigiLocker can plug in without changing the sign-in design. Not tested against DigiLocker, and it needs requester registration first. Present it as planned. The demo's DigiLocker screen is labelled "simulated", returns sample documents, and asks for no Aadhaar number, OTP or PIN.

### Hosting

**Chosen on 2026-12-29: Supabase (Mumbai) for the database and files, Google Cloud Run (Mumbai) for the FastAPI service.**

| Part | Where | Free allowance |
|---|---|---|
| Postgres with pgvector, files, sign-in | [Supabase](https://supabase.com/pricing), `ap-south-1` | 500 MB database, 1 GB files, 50 MB per file |
| FastAPI container | [Cloud Run](https://cloud.google.com/run/pricing), `asia-south1` | 2 million requests, 180,000 vCPU-seconds and 360,000 GiB-seconds a month |

- Local development keeps Docker Compose with Postgres and MinIO.
- Files use [Supabase's S3-compatible storage](https://supabase.com/docs/guides/storage/s3/compatibility), so `storage_service.py` should need only new settings. Not tested.
- Cloud Run sleeps when idle, so the first request is slow. Open the app before a demo.
- Expect Cloud Run to need a billing account with a card (not confirmed). Set a budget alert. Without a card, [Azure for Students](https://azure.microsoft.com/en-us/free/students) gives $100 to full-time students.
- The Supabase free plan has no automatic backups. Demo data must be re-loadable from a script.

**Before real patient data:** Supabase's [terms](https://supabase.com/terms) (7b) forbid storing "protected health information (as defined in HIPAA)" without a signed agreement, offered only on a paid add-on. HIPAA is US law and may not cover this app's data; get that confirmed in writing. Paid backups are needed too.

| Option not chosen | Why |
|---|---|
| Render, Railway | No India region |
| One virtual machine running everything | Server upkeep; Oracle's free one can be [reclaimed when idle](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm); AWS Lightsail costs money and its smallest has 0.5 GB of memory |

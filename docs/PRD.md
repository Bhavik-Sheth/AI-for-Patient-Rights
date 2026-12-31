# ArogyaOne: Demo Product Requirements Document

Status: **draft for approval**, 2026-12-31.

This document says what to build for the competition demo and how to tell it is done. The full product scope is in [CONTEXT.md](CONTEXT.md), the technical design in [architecture.md](architecture.md), screen-by-screen journeys in [user-journeys.md](user-journeys.md), and model choice in [model-provider.md](model-provider.md). Those files also cover work after the demo; if it is not listed here, do not build it yet. Lines marked **(PRD call)** are new decisions made here; check those first.

## 1. Summary

A Flutter app, backed by one FastAPI service, that helps a patient's family during a hospital crisis in Maharashtra: what their rights are, what to do next, and what insurance will pay. An AI case agent does the work, and states a right, deadline or eligibility only with a quoted official source.

**Primary user:** a family member at the hospital, stressed, on a phone, often not comfortable in English.

**Scope:** a competition demo in Mumbai with made-up data.

## 2. Goals and non-goals

**Goals**

1. A family learns their right, with its source, and has something to show at the desk within a minute.
2. One case file carries through rights, help and insurance, so nothing is typed twice.
3. The agent handles a situation it was not built around.
4. No unsupported right, deadline or eligibility claim reaches the user.

**Non-goals**

- Legal, medical or financial advice. The app informs and drafts; the family decides and sends.
- Filing on portals for the user. It prepares; they submit.
- Real patient data. The conditions for using it are in [model-provider.md](model-provider.md) and [CONTEXT.md §16](CONTEXT.md).
- States other than Maharashtra, hospital-side claim exchange (NHCX), server push, an admin tool.
- Improving the old React app. It is a design reference and stops signing in after the auth change.

**It has failed if** it states a wrong right confidently, needs sign-up before helping, or is only a chat window with no case, timers or actions.

## 3. Functional requirements

### 3.1 Case agent

| ID | Requirement | Done when |
|---|---|---|
| AG-1 | Takes a problem by typed text, voice or buttons and asks only the facts that change the answer | The lead story asks hospital name and type, fitness to leave, and insurance, and nothing already known |
| AG-2 | Searches official sources and quotes the passage with a link | Every right, deadline and eligibility statement carries a quote and link |
| AG-3 | A second model call checks that the passage supports the statement | A planted unsupported claim is replaced by "I could not confirm this" and a helpline |
| AG-4 | Gives ordered steps: now, today, this week | Plan is saved to the case and changes when a new fact arrives |
| AG-5 | Uses the tools in [architecture.md §4](architecture.md), with approval for sends, filings, fetches and files leaving the phone | Nothing is sent or fetched without a tap; each tool call is logged on the case |
| AG-6 | Remembers the conversation and the case | A follow-up question is answered without restating facts |
| AG-7 | Ignores instructions found inside documents and web pages | A test document containing instructions changes no behaviour |
| AG-8 | Stops at a step limit per turn | A looping request ends with a partial answer and says so |

**(PRD call)** Progress is streamed at once, but a right or deadline is shown only after AG-3 passes.

### 3.2 Patient rights (USP 1)

| ID | Requirement | Done when |
|---|---|---|
| RT-1 | Covers discharge held over a bill (lead), emergency care or deposit demand, records refused, overcharging, and one chosen on the spot | All five answered with correct quotes |
| RT-2 | Applies a rule only where it fits (state, private or government hospital) | A government or out-of-state case does not show the Maharashtra private-hospital rule |
| RT-3 | Full-screen desk card, read aloud, language switch | Opens offline in under a second once saved |
| RT-4 | Time-stamped evidence log: notes, photos, staff names | A staff reply appears on the timeline with its time |
| RT-5 | Timer for legal or promised limits, with a local notification and a suggested escalation | The 24-hour grievance timer fires with the app closed |
| RT-6 | Complaint draft filled from the case; user edits, shares or downloads | Draft has hospital, dates, facts and the quoted rule |
| RT-7 | Escalation ladder with contacts | Each rung shows who, how and when to move up |

**Watch for overcharging:** today's cited rule covers displayed rates. The itemised-bill right is in the 2026 Bill, which is not known to be in force, so the app must not state it as current.

### 3.3 Insurance (USP 3)

| ID | Requirement | Done when |
|---|---|---|
| IN-1 | Add a policy by photo or PDF; user confirms each read field | Unconfirmed fields are never used |
| IN-2 | Summary: sum insured, room rent limit, co-pay, waiting periods, exclusions, TPA contact | Each value shows the line or clause it came from |
| IN-3 | Cashless approval (1 hour) and discharge (3 hours) timers, with escalation draft | No timer starts without a known send time; PM-JAY, CGHS and ESIC do not get these timers |
| IN-4 | Rejection or deduction: plain reason, policy clause, missing proof, appeal draft, next route | A sample letter gives an appeal to the grievance officer; says so if no clause is cited |
| IN-7 | Bima Bharosa, then Ombudsman, then consumer commission | Ombudsman shown before consumer commission, and closed if a case is already filed |

### 3.4 Next best action (USP 2)

| ID | Requirement | Done when |
|---|---|---|
| NB-1 | Matches money sources to the case: schemes, charity beds, relief funds, NGOs, loans last | Each match shows why it fits, likely / maybe / unlikely, documents held and missing, call or link, last-checked date |
| NB-2 | Blood banks, ambulance, medicine stores | Stock is never promised; user is told to call first |
| NB-3 | Small Mumbai directory, each row with source and date, loadable from a script | A row without source or date is rejected on load |

### 3.5 Case, documents and access

| ID | Requirement | Done when |
|---|---|---|
| CA-1 | One case holds patient, hospital, costs, policy, documents and timeline | A detail entered in one tab appears in the others |
| CA-2 | Scan bills, policy, ID and discharge papers as [architecture.md §14](architecture.md) sets out | If consent is refused or the phone is offline, fields can be typed |
| CA-3 | Guest mode for intake, answer, desk card, emergency, help matches and drafts | No sign-up on the lead story; server stores nothing about the guest |
| CA-4 | Google sign-in; the guest case moves to the account | Nothing is lost on sign-up |
| CA-5 | Emergency screen: numbers and helplines, button on every screen | Works offline on first launch |
| CA-6 | Simulated DigiLocker, labelled as such | Returns sample documents; asks no Aadhaar number, OTP or PIN |
| CA-7 | Delete my data | Rows and files are gone |

**(PRD call) Guest API.** A guest case exists only on the phone, so `POST /cases/{id}/agent` cannot serve it. Add `POST /agent`: the phone sends the case context and history each turn, the server stores nothing, and the step log stays on the phone. It needs a real rate limit, because the current limiter does nothing.

**(PRD call)** Storing a file, policy or claim on the server needs sign-in.

### 3.6 Languages

| ID | Requirement | Done when |
|---|---|---|
| LG-1 | English and Hindi: interface, answers, desk card, voice in, read-aloud | The lead story runs fully in Hindi |

## 4. Quality and safety requirements

| ID | Requirement |
|---|---|
| Q-1 | First agent response under 5 seconds; plan streamed |
| Q-2 | Emergency screen, saved plan and desk card open offline in under a second |
| Q-3 | Only people on a case can read it, its files or exports |
| Q-4 | Login tokens are verified; no patient details in logs; files and database encrypted, hosted in India |
| Q-5 | Names, phone and policy numbers are removed before model calls, with consent. **(PRD call)** Use placeholders and restore them afterwards, so drafts keep the names |
| Q-6 | With the model down: saved plan, helplines and plain templates only, no new advice |
| Q-7 | The app says AI produced the answer and never asks for OTPs, passwords or card numbers |
| Q-8 | No paid placement; never suggest paying for blood or organs |

## 5. Starting point

The repository has a React web app and a FastAPI backend that has not been run end to end. Cases, timeline, drafts, templates and a search pipeline exist in part. Insurance, help matching, the agent and the mobile app do not. No legal documents are in the repository.

Checked in code today: tokens are decoded without signature verification, SQL logging is on, cross-origin access allows any origin with credentials, the rate limiter is empty, and Qdrant is still used. The full list of fixes is in [architecture.md §8](architecture.md).

## 6. Milestones

Build in this order. Each ends with its check passing.

| # | Milestone | Requirements | Done when |
|---|---|---|---|
| M1 | Secure backend on Postgres and pgvector; Qdrant and Redis removed ([tasks](architecture.md)) | Q-3, Q-4, Q-5 | A second user cannot read the first user's case or files, and search works with only Postgres |
| M2 | Official sources and first case studies indexed | AG-2 | Search returns the right passage for 20 test questions |
| M3 | Agent, app shell, guest API, cited answers, desk card, emergency | AG-1 to AG-8, RT-1 to RT-7, CA-1, CA-3 to CA-5 | RT-1 passes |
| M4 | Documents, policy reading, claim timers | CA-2, IN-1 to IN-3 | Journey 2 runs from policy photo to escalation draft |
| M5 | Help matching and Mumbai directory | NB-1 to NB-3 | Journey 1 continues into help sources |
| M6 | Appeals, portal hand-off, simulated DigiLocker, delete data | IN-4, IN-7, CA-6, CA-7 | Journey 3 runs on a sample letter |
| M7 | Hindi | LG-1 | The demo journey runs in Hindi |

No dates are set: the competition date is not recorded.

## 7. Acceptance for the demo

1. The story in [CONTEXT.md §7](CONTEXT.md) runs on a real phone, start to finish: policy photo, stuck approval, discharge hold, help for the gap, deduction appeal.
2. It runs again in Hindi.
3. An unseen situation gets a sourced answer or an honest "could not confirm".
4. Twenty made-up cases (English and Hindi) produce **zero unsupported** right, deadline or eligibility statements. **(PRD call)**
5. With the network off, the emergency screen and saved desk card still work.

## 8. Dependencies and open items

| Item | Blocks | Owner |
|---|---|---|
| Supabase project (Mumbai), Sarvam key with training off, Google sign-in client | M1 | You |
| Sarvam tool calling and Hindi reading are untested | M3, M4 | Developer; test early |
| Sarvam's listed price was introductory until the end of 2026 | Cost | You |
| Mac for the iPhone build | iPhone demo | Available |
| Competition date and team size | Planning | You |
| Success measure in real use, running costs, how families find the app | Presentation | You |

## 9. Risks

| Risk | Response |
|---|---|
| Three USPs is a lot | Build one journey across all three; everything else waits |
| Wrong right or deadline | AG-2, AG-3 and acceptance item 4 |
| Stale directory data | Source and last-checked date shown on every entry |
| Policy read wrongly | User confirms; clause shown |
| Law changes | Sources are dated; watch the Act's commencement and draft rules |

# ArogyaOne: Full project context

**AI for Patient Rights.** A mobile app that stands beside a patient's family during a hospital crisis: what are your rights, what can you do next, and will insurance pay.

As of 31 December 2026. First audience: a competition, starting with a presentation round that shows the full scope. First state: Maharashtra. Demo city: Mumbai.

---

## 1. Problem

A family in a hospital faces several problems at once, under time pressure:

- **They don't know their rights.** A discharge is held over a bill, records are refused, costs were never explained.
- **They don't know where to get help.** Money, blood, medicines and schemes are scattered across many places.
- **Insurance is opaque.** Approval is delayed, amounts are deducted, claims are rejected with reasons nobody understands.

Most tools help with one of these, usually after the bill or rejection. The family needs help while it is happening.

## 2. Who it is for

| User | Need |
|---|---|
| Family member or attendant (primary) | Fast, plain answers on a phone, often stressed, often not in English |
| Patient | Understand rights, costs and cover |
| Accident helper (a stranger) | Get the victim treated and leave without trouble |
| Later: hospital help desks, NGOs, social workers | Guide families through the same steps |

## 3. The idea

The family describes the situation once. The app answers from three sides, the three USPs.

```
                  "What is happening?"  (speak, type, or tap)
                               │
                    Patient case file
              (hospital, bill, policy, documents)
                               │
      ┌────────────────────────┼────────────────────────┐
      │                        │                        │
 1. RIGHTS                2. NEXT BEST ACTION      3. INSURANCE
 What you are owed        What to do and where     What is covered,
 and how to enforce it    to get help              and how to get paid
```

**The core is an intelligent AI case agent.** It is not a casebook or a set of fixed guides. It takes any problem in the family's own words, works out what matters, looks up official sources, connects to the required systems and portals, plans the next steps, carries them out with the family's approval, and follows up until it is resolved.

| The agent | Example |
|---|---|
| Understands | A voice note in Hindi, a photo of a bill, a rejection letter |
| Finds out | Asks what is missing; reads documents; pulls them from DigiLocker with consent |
| Looks up | Laws, rules, regulator circulars and scheme guidelines, and quotes what it relies on |
| Plans | What to do now, today and this week, and re-plans when something changes |
| Acts | Drafts, calls, shares, fills complaints for the right portal, starts timers |
| Follows up | Checks whether the deadline passed or a reply came, and escalates |
| Anticipates | Proactively raises schemes, rights, contacts and steps the family did not know existed, so did not ask about |

### Why not just ask a general chatbot?

A general chatbot such as ChatGPT can talk through a grievance. Getting the rest out of it is slow, and much of it it does not have.

| Point | What ArogyaOne does |
|---|---|
| **Reliable legal answers** | A model left free can invent things. Answers are grounded in ingested laws and past case studies (privacy respected), with the right contacts and a proactive guide through the process |
| **Patient history** | Holds a proper medical history, not a PDF or two, and combines it with the family's finances to give application paths and actions through the integrations |
| **One place for the whole journey** | From grievance to next steps, donors and NGOs, using information a chatbot does not have, including a donor network that keeps growing |
| **Insurance on file** | Office and personal policies are already there, with the steps to claim. At the hospital the user says what happened and gets the insurance position and best course of action |
| **Privacy, India first** | Built around India: DigiLocker, consent for every document, hosting and processing in India |

---

## 4. USP 1: Patient rights assistance

Advice based on the actual situation, using the patient's details.

| Feature | What it does |
|---|---|
| Situation intake | Voice, text or buttons; asks only the few questions that matter |
| Any situation | Works from official texts, so it is not limited to a list: discharge held over a bill, records refused, emergency care or deposit demand, overcharging, consent not explained, rude or discriminatory treatment, body not released, and others |
| Your right, with source | One plain sentence and the law or rule behind it |
| Next steps | Ordered actions: now, today, this week |
| Show-the-desk card | Full-screen card to show hospital staff, readable aloud |
| Live timer | Counts legal or promised time limits and prompts escalation |
| Evidence log | Time-stamped notes, photos, bills, names of staff |
| Escalation ladder | Hospital grievance cell, local supervising authority, medical council, consumer commission, police where relevant |
| Drafts | Complaint letters filled from the case file |
| Follow-up chat | Questions about your own case |

**Example:** "They won't discharge my father until we pay." The app gives the rule that a patient may not be detained for unpaid bills, a card for the billing desk, the grievance cell to call and a complaint draft. It also says the bill is still owed, and moves to money help.

### Sub-feature: accident bystander mode

A stranger brings an accident victim to hospital and is asked to sign, pay or stay. They are not family and do not need to sign as family. The app gets treatment started, protects the helper, and hands over to the real family. The helper taps **"I brought someone in"**. No login; the desk card works offline.

| Step | What the app does |
|---|---|
| 1. At the desk | Shows and reads aloud in English, Hindi or Marathi: "I am not a relative. I brought an accident victim. Please start emergency treatment now. Please give me an acknowledgement with the time and place." |
| 2. If refused | One-tap call to 112, and a timed note of who refused |
| 3. Protect the helper | No registration or admission payment, no signing as relative, may leave at once (only an eyewitness is asked for an address), name is optional |
| 4. Belongings | Helper and a staff member list phone, wallet and ID together, against a signature |
| 5. Hand over | Staff take the phone and ID; tracing the family is the job of the hospital and police. Optional: if the lock screen shows an emergency contact, the helper sends them the hospital name and time |
| 6. Family takes over | A messaged family member opens a link to the case (or starts one): cashless accident treatment, insurance, blood and money help |

These road accident protections do not automatically cover other emergencies, such as a fall. There the app still pushes for immediate treatment but does not promise the same protections.

## 5. USP 2: Next best action

"We are stuck. What can our family do right now?" The app finds what is needed and suggests sources, fastest first.

| Need | What the app suggests |
|---|---|
| **Money** | Government schemes (PM-JAY, MJPJAY, ESIC, CGHS), charity-hospital reserved beds (helpline 1800 123 2211), Chief Minister and Prime Minister relief funds, NGOs and trusts, employer support, crowdfunding, and loans as the last option |
| **Blood** | Nearby blood banks with stock (e-RaktKosh), and a ready request message for friends and family |
| **Medicines** | Jan Aushadhi stores, generic-name lookup to ask the doctor about, hospital and NGO medicine help |
| **Donors** | Blood: a growing network of real, verified donors who opt in, plus donor drives and NGOs. Organs: only the official registration and allocation process (NOTTO) |
| **Transport** | Ambulance (108) |
| **Other care** | Government or charity hospitals nearby, second opinion, free-stay shelters for relatives, counselling helplines |

Each suggestion shows why it fits the case (income, ration card, illness, district), likely eligibility (**likely / maybe / unlikely**, never a promise), documents needed and which the family already has, one-tap call, directions or apply link, and the date last checked.

A **family task board** lets relatives split the work: one arranges blood, one collects income proof, one visits the trust.

## 6. USP 3: Insurance claim assistance

Covers personal, family floater, company (group) and government scheme cover.

| Stage | Features |
|---|---|
| **Any time** | Add a policy by photo or PDF. Plain summary: sum insured, room rent limit, co-pay, waiting periods, exclusions, TPA contact |
| **Before admission** | "Am I covered?" check, network hospital check, estimated out-of-pocket with the clauses behind it |
| **Cashless** | Pre-approval document checklist, approval and discharge timers, escalation when time passes |
| **Reimbursement** | Document checklist, submission deadline reminders, status tracker |
| **Deduction or rejection** | Reason in plain words, compared with the policy clause, missing proof listed, appeal drafted |
| **Escalation** | Insurer grievance officer, then Bima Bharosa (IRDAI), then Insurance Ombudsman, then consumer commission. The Ombudsman will not take a matter already before a court or consumer commission, so it comes first |
| **Other issues** | Renewal or portability questions, pre-existing disease disputes, TPA delays, employer HR follow-up |

Office and personal policies can be saved in advance, so at the hospital one message about what happened brings back the cover, the claim steps and the best course of action.

Company policies also go through HR and the TPA. ESIC, CGHS and PM-JAY have their own grievance channels and do not use the insurer route.

## 7. How the three work together

One family, one hospital stay. This is also the demo story, led by the discharge hold.

| Moment | What happens | USP |
|---|---|---|
| Admission | Policy is photographed; app shows the room rent limit to watch | 3 |
| Day 3 | Cashless approval is stuck; timer runs, escalation is drafted | 3 |
| Discharge day | Insurer pays part; hospital holds the patient over the rest | 1 |
| Same hour | App matches a scheme, a charity bed provision and NGOs for the gap | 2 |
| After | Deduction is appealed with the evidence already logged | 3, 1 |

The shared **case file** makes this one app: a detail entered once is used everywhere.

**Why now:** the discharge-day rule applies today. A new Maharashtra Act has been passed, and the publication of its draft rules for objections is when the detention ban is likely to be kept or lost (section 20).

## 8. Shared features

- **Patient case file:** patient, hospital, diagnosis as told, costs, insurance, documents, timeline. Several family members can join.
- **Document vault:** camera scan of bills, discharge summary, policy, ID; the app reads key fields and the user confirms them.
- **Medical history:** past records built into a proper history (uploads, and ABHA records with consent), used with finances and insurance to choose schemes, claims and next actions. Optional and deletable.
- **Insurance wallet:** office and personal policies kept ready before an emergency.
- **Proactive assistant:** raises what the family may not know about, such as a scheme they fit or a deadline coming up.
- **Contacts:** the desks, officers, helplines, NGOs and donors relevant to the case.
- **Languages:** English, Hindi, Marathi; voice in and read-aloud out.
- **Offline:** emergency numbers, the bystander's desk sentence, saved case plans and desk cards.
- **Notifications:** timers, deadlines, claim status reminders.
- **Guest mode:** urgent help without signing up.

---

## 9. Screens

**Bottom tabs:** Home, Case, Get help, Insurance. An **Emergency** button sits at the top of every screen. Screens are views of the case agent: it chooses the questions, the answer and the next action.

| ID | Screen | What is on it |
|---|---|---|
| H | Home | "What is happening?" button, three doors, "I brought someone in" |
| S1 | Intake | Speak, type or tap; follow-up questions |
| S2 | Situation | Your right with source, steps, timer |
| S3 | Desk card | Full-screen card, read aloud, language switch |
| C1 | Case timeline | Events, notes, photos, names of staff |
| C2 | Documents | Bills, policy, ID, discharge papers |
| C3 | Scan and confirm | Camera, then read fields for the user to correct |
| C4 | Draft | Complaint or appeal, editable, share or download |
| C5 | Family tasks | Who is doing what; invite by link |
| G1 | Needs | Money, blood, medicines, donors, transport, other care |
| G2 | Matches | Sources with likely / maybe / unlikely |
| G3 | Source detail | Why it fits, documents, call or directions, last checked |
| I1 | Policies | Add and list cover |
| I2 | Policy summary | Sum insured, room rent limit, co-pay, waiting periods, exclusions |
| I3 | Coverage check | "Am I covered?" and estimated out-of-pocket |
| I4 | Claim tracker | Stage, documents, timers |
| I5 | Rejection explainer | Reason in plain words, clause, missing proof, next route |
| B1 | Helper card | Bystander desk card |
| B2 | Helper steps | Protections, 112, belongings list |
| B3 | Handover | Record of handover, optional message to family |
| E | Emergency | Offline emergency numbers and helplines |
| P | Profile | Language, state, privacy, delete my data |
| M | Medical history | Records, timeline of conditions, what is shared |
| D | Donor sign-up | Blood group, area, availability, consent |

```mermaid
flowchart TD
    H["H Home"] --> S1["S1 Intake"]
    H --> B1["B1 Helper card"]
    H --> G1["G1 Needs"]
    H --> I1["I1 Policies"]
    H -.-> E["E Emergency"]
    H -.-> P["P Profile"]
    P --> M["M Medical history"]
    P --> D["D Donor sign-up"]
    S1 --> S2["S2 Situation"]
    S2 --> S3["S3 Desk card"]
    S2 --> C4["C4 Draft"]
    S2 --> G1
    S2 --> C1["C1 Case timeline"]
    C1 --> C2["C2 Documents"]
    C2 --> C3["C3 Scan and confirm"]
    C1 --> C5["C5 Family tasks"]
    G1 --> G2["G2 Matches"]
    G2 --> G3["G3 Source detail"]
    I1 --> I2["I2 Policy summary"]
    I2 --> I3["I3 Coverage check"]
    I1 --> I4["I4 Claim tracker"]
    I4 --> I5["I5 Rejection explainer"]
    I5 --> C4
    B1 --> B2["B2 Helper steps"]
    B2 --> B3["B3 Handover"]
```

**Rules for every screen**

- Offline screens work without internet; anything that needs it says so.
- If the app is not sure, it says so and gives a helpline. It never guesses a right or a deadline.
- The app drafts; the user sends.
- Language can be switched on any card without losing the screen.
- An invite link shows one case only, can be viewed without an account, and can be withdrawn.
- A guest case stays on the phone until sign-up. No sign-up is needed for the situation, desk card, helper card or emergency screens.
- The helper's record stays on the helper's phone unless they share it.

## 10. User journeys

These show how the agent behaves; they are not fixed scripts.

### Journey 1: Discharge held over a bill (lead story)

A family member at the billing desk, angry and scared, with no money in hand. Success: they know the right, have shown it, and have a way to cover the gap.

1. Taps "What is happening?" and says "They won't let my father go until we pay."
2. The agent asks: which hospital, private or government, is the patient well enough to leave, is there insurance.
3. It answers with the right, its source and the steps, and says the bill is still owed.
4. The user shows the desk card.
5. The reply and staff name go on the timeline with the time.
6. It gives the grievance cell contact and starts a 24-hour hearing timer for a patient still under treatment.
7. It drafts the complaint; the user edits and sends it.
8. "Help me pay" leads to schemes, charity beds and NGOs, with the documents each needs.

Variations: outside Maharashtra or a government hospital, do not apply the Maharashtra private-hospital rule; say what is not known and give general routes. Threats or force: show 112 first. Insurance not yet replied: switch to Journey 2. Body not released after a death: same flow, calmer tone, no money screens until asked.

### Journey 2: Cashless or discharge approval is stuck

1. Photograph the policy; confirm the fields read.
2. See the summary with room rent limit and co-pay flagged, with the clause.
3. Pick "approval" or "discharge" and enter when the hospital sent the request.
4. A 1-hour or 3-hour timer runs; the app notifies when it passes.
5. It drafts the escalation to insurer and TPA, noting that extra charges from a discharge delay beyond 3 hours are the insurer's cost.

Variations: if the send time is unknown, ask the insurance desk; never start a timer on a guess. Company policy: add HR and TPA. PM-JAY, CGHS or ESIC: a different route, without these timers.

### Journey 3: Claim rejected or partly deducted

1. Scan the rejection letter.
2. Read a plain explanation beside the policy clause; the app says if the letter cites no clause.
3. See which proof is already in the case and which is missing.
4. Send the drafted appeal to the insurer's grievance officer.
5. After the reply, or a month, move to Bima Bharosa, then the Ombudsman (one-year limit, ₹50 lakh cap).

Variations: rejection for non-disclosure after 60 months of cover is flagged, as only established fraud allows it. A filed consumer case closes the Ombudsman route. If the reason is unclear, show the letter's own words.

### Journey 4: "We can't arrange money or blood"

1. Pick money, blood or both; answer only what matching needs (income, ration card, age, illness, blood group, area).
2. See matches, fastest first, loans last.
3. Open a source: why it fits, documents held and missing, call or directions, date checked.
4. Assign it to a relative, who gets a link to this case only.

Variations: no match, show scheme helplines and the hospital social worker. Scheme needs approval at admission, say it may be too late here and show what still applies. Blood stock unconfirmed, say to call before travelling.

### Journey 5: A stranger brings an accident victim

1. Tap "I brought someone in" and show the card; it is read aloud, offline, without login.
2. If refused, call 112 and note who refused and when.
3. See protections: no payment, no signing as relative, name optional.
4. List belongings with a staff member; both sign.
5. Hand over and leave; optionally message an emergency contact.
6. The family opens the link and starts their case.

Variations: not a road accident, still push for treatment without promising road accident protections. Helper is a relative, go to normal intake.

---

## 11. The case agent

One agent works each case in a loop: understand, gather what is missing, look up sources, plan, act, follow up.

| Tool | Does | Needs the user's OK |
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
- Text inside documents and web pages is information, never instructions.
- Each turn has a step limit, and every tool call is logged on the case.

**Knowledge:** official texts and past case studies (published judgments and orders, or anonymised cases shared with consent) are collected, split, indexed and dated, then searched with hybrid search and corrective retrieval. A case study shows how a matter went; a right or deadline is still quoted from the law itself. Help sources, contacts and donors are database rows with a source and date.

## 12. Integrations

| System | For | How it connects |
|---|---|---|
| [DigiLocker](https://www.digilocker.gov.in/web/partners/requesters) | Sign-in and documents, with consent | OAuth 2.0 and OpenID Connect. Requires registration as a requester organisation (PAN, GST, incorporation papers). Aadhaar and driving licence are confirmed documents; health policy, ration card, income certificate and ABHA are not confirmed |
| [ABDM](https://sandbox.nha.gov.in/) (ABHA) | Health records, with consent | Developer sandbox first; production access for an app like this is unknown |
| [Bima Bharosa](https://bimabharosa.irdai.gov.in/), [Insurance Ombudsman](https://www.cioins.co.in/) | Insurance complaints | No API found: the agent prepares the complaint, the family submits it on the portal |
| e-Jagriti | Consumer complaints | Same hand-off |
| [API Setu](https://apisetu.gov.in/) | Government APIs | Where scheme and hospital APIs are to be sought |
| e-RaktKosh, myScheme, PM-JAY hospital list, Jan Aushadhi | Blood stock, schemes, hospitals, medicine stores | No API confirmed: link out, or load official lists |
| NHCX | Claims exchange | For payers and providers; outside the first version |
| Phone | 112 and 108 calls, maps, share, email | Needs nobody's approval |

For the competition demo, DigiLocker is a screen labelled "simulated" that returns sample documents and asks for no Aadhaar number, OTP or PIN.

---

## 13. Technology

| Part | Choice |
|---|---|
| Mobile app | Flutter for Android and iPhone: camera, voice, location, notifications, encrypted offline storage. All app code is Flutter; packages may use Swift inside |
| Backend | One FastAPI service (Python) |
| Database | Postgres with pgvector, on Supabase |
| Files | Supabase Storage (S3-compatible) |
| Hosting | Supabase and Google Cloud Run, both in Mumbai |
| Sign-in | Supabase Auth; Google sign-in for the demo, DigiLocker in the pitch |
| Model | Sarvam 105B; fallback Claude on Amazon Bedrock's India profile |
| Embeddings | EmbeddingGemma 2 on Sarvam (768 dimensions) |
| Local development | Docker Compose with Postgres and MinIO |

The React web screens serve only as a design reference.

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

### Data

| Table | Holds |
|---|---|
| user_profiles | Language, state |
| cases | Patient details, hospital type, state, situation, status |
| case_timeline_events | Notes, staff names, replies |
| case_attachments | Files, read fields, "confirmed by user" |
| complaint_drafts, templates | Complaints and appeals |
| case_members, share_links | Who can see a case |
| policies | Cover details and clauses |
| claims, claim_events | Stage, amounts, reason |
| timers | Start time, limit, source rule |
| tasks | Family task board |
| agent steps | Tool calls, sources cited, approvals |
| help sources | Hospitals, blood banks, funds, NGOs, stores, with source and date |
| donors | Opted-in blood donors: group, area, availability, consent |
| medical records | The patient's history, with consent |
| legal documents and chunks | Official texts and case studies for search |

### Main API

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

Timers run as local notifications, so the demo needs no push service; the server keeps the start time so family members see the same clock.

### Performance targets

| Need | Target |
|---|---|
| Emergency numbers, saved plan, desk card | Work offline, open in under a second |
| Agent reply | First response under 5 seconds; full plan streamed as it is built |
| Demo scale | Tens of users |

## 14. Reading documents and languages

| Case | Read by |
|---|---|
| Printed photo, Android | On the phone, Google ML Kit (bundled Devanagari model) |
| Printed English photo, iPhone | On the phone, Google ML Kit |
| Printed Hindi or Marathi photo, iPhone | Sarvam Document AI, after consent |
| Handwriting or a poor result | Sarvam Document AI, after consent |
| PDF with text | The server |
| Scanned PDF | Sarvam Document AI |

The user picks the document's language before taking a photo. A photo sent to Sarvam carries names and policy numbers, and the consent screen says so. If the user refuses or is offline, they type the details. The user confirms every read field before it is used.

The agent answers in English, Hindi or Marathi. It searches sources in English and quotes them in their original language with an explanation. Voice input and read-aloud use the phone's own features.

**iPhone needs:** a Mac with Xcode (available). A free Apple account installs for 7 days at a time; TestFlight or the App Store needs the $99 a year programme; the App Store also requires a privacy-friendly sign-in option beside Google, so Sign in with Apple is added before release.

## 15. When things fail

| Failure | What happens |
|---|---|
| No internet | Emergency screen and saved plan work; uploads queue |
| Model down | Saved plan, helplines and plain draft templates; no new advice |
| Unreadable document | Enter fields by hand |
| No matching source | Say so; show scheme helplines |
| Source older than its check date | Show "last checked" clearly |

## 16. Trust, safety, privacy and security

- Information and drafting help, not legal, medical or financial advice. The family decides and acts.
- Nothing is sent, filed or shared without the family's approval.
- No lender, hospital or insurer is promoted or paid for placement.
- Never suggest paying for blood or organs; both are unlawful. Donors are never listed publicly; a donor's contact is shared only when they agree to a request.
- Medical history and finances are used only with consent, for that user's own case.
- Patient details are not shared outside the case without clear consent.
- Health and policy documents are encrypted, access-controlled and deletable; "Delete my data" removes rows and files. Build to the Digital Personal Data Protection Act 2023 (main duties reported to start 13 May 2027).
- Every case, file and export requires a verified login and an ownership check. Patient details are kept out of logs.
- Guest cases stay on the phone; the server keeps nothing from guest intake.
- Share links are read-only, limited to one case, expire and can be withdrawn.
- Names, phone and policy numbers are removed from text before it goes to the model, with consent asked.
- The app never asks for OTPs, passwords or card numbers.
- Emergency numbers are shown before any long form.

**Before real patient data**

- Sarvam must confirm in writing: processing and storage in India, no training on inputs, retention period, and that this app is allowed. Turn its training opt-out on.
- Supabase's terms forbid "protected health information (as defined in HIPAA)" without a signed agreement on a paid add-on; get written clarity on whether this applies. Paid backups are needed.
- NVIDIA's and Groq's hosted trial services are not used for real data.

---

## 17. Demo and roadmap

| Phase | Contents |
|---|---|
| **Demo** | The story in section 7: the agent handling discharge held over a bill (lead), emergency care or deposit demand, records refused, overcharging, and one situation chosen on the spot; a small Mumbai help directory; simulated DigiLocker; policy photo to summary; cashless timer; one rejection appeal; English and Hindi |
| **Version 1** | Full Maharashtra source collection and directory, reimbursement tracking, Marathi, family sharing |
| **Later** | More states, consent truth-check, insurer rejection patterns, partnerships with NGOs and help desks |

**Build order:** (1) secure backend on Postgres with pgvector; (2) collect and index official sources; (3) agent, app shell, cited answers, emergency screen; (4) documents, policy reading, claim timers; (5) help finding and eligibility; (6) appeals, portal hand-off, simulated DigiLocker; (7) Hindi. Family tasks, bystander mode, Marathi, sharing, medical history and the donor network follow the demo.

## 18. Decisions

| Topic | Decision |
|---|---|
| Name | ArogyaOne |
| USPs | Rights assistance, next best action, insurance claim assistance |
| Intelligence | An AI agent grounded in official sources, not a casebook |
| Platform | Flutter mobile app, Android and iPhone |
| Area | Maharashtra first; Mumbai demo |
| Backend | One FastAPI service |
| Stores, hosting | Supabase and Cloud Run in Mumbai |
| Sign-in | Supabase Auth with Google for the demo; DigiLocker-based login in the pitch |
| Model | Sarvam, with Claude on Bedrock as fallback |
| Screens | Four bottom tabs; guest case on phone; family join by link; private helper record |
| Scope | Time is not a limit on scope for now |

## 19. Risks and open questions

| Risk | Response |
|---|---|
| Three USPs is a lot | Present the full scope; build one journey across all three first |
| Appeal letters are a crowded space | Lead with help during the stay, not after |
| The agent states a wrong right or deadline | Quote the official passage, check it, say when nothing is found |
| Stale scheme, NGO or helpline data | Source and date on each entry; small at first |
| Portals and DigiLocker need approval or lack an API | Present those connections as planned; hand off to the portal |
| Policies read wrongly | Show the clause; user confirms; never state cover as certain |
| AI advice may count as legal advice; the model provider requires a qualified person | Open: add a lawyer or legal aid reviewer, or limit the model to general explanation |
| The detention ban may end when new rules are made | Present it as today's rule; watch for the commencement notification and draft rules; have a lawyer confirm |

**Open questions for the presentation**

- Which other products exist (the case against a general chatbot is in section 3)
- Who pays to keep it running
- How a family finds the app in the middle of an emergency
- How to measure that it helped
- How blood donors are recruited and verified
- What families and hospital staff who have been through this say
- Visual style

## 20. Domain facts (checked 29 December 2026)

**Read** means the official text was read. **Seen** means only search results or a page summary. Re-check before use.

### Hospital rights in Maharashtra

| Fact | Status |
|---|---|
| A patient may not be detained, or a body withheld, over unpaid bills (rules 11-M, 11-L) | Read: [2021 gazette](https://amc.gov.in/wp-content/uploads/2024/05/THE-MAHARASHTRA-NURSING-HOMES-REGISTRATION-AMENDMENT-RULES-2021.pdf) |
| Emergency basic life support regardless of ability to pay; records copies; rates displayed; grievance hearing in 24 hours for a patient under treatment (11-J, 11-Q, 11-B) | Read: same gazette |
| The Clinical Establishments Bill 2026 keeps emergency care, records copies and displayed rates, and adds itemised bill, second opinion and discharge card | Read: [Joint Committee text](https://prsindia.org/files/bills_acts/bills_states/maharashtra/2026/Joint_Committee_Report.pdf) |
| The same bill has no ban on detention or withholding a body and no grievance time limit | Read: same text |
| Passed by the Assembly on 16 and Council on 17 December 2026; starts only on a notified date; no assent or notification found | Seen: news reports |

**Does the detention ban survive the new Act?** Probably, for a while (our reading, not legal advice). Under [section 25 of the Maharashtra General Clauses Act](https://cdnbbsr.s3waas.gov.in/s36a4cbdaedcbda0fa8ddc7ea32073c475/uploads/2025/02/20250210749307506.pdf) (read), rules under a repealed and re-enacted law continue unless the new law says otherwise, so far as they do not conflict, until replaced. A hospital could argue the new law is not a re-enactment or gives no power for such a ban. Draft new rules must be published for objections. The Bombay High Court is [quoted](https://www.barandbench.com/columns/can-hospitals-hold-patients-hostage-over-unpaid-bills) as holding that detention for an unpaid bill is not allowed (seen; judgments not read).

### Accident helpers (road accidents only)

| Fact | Status |
|---|---|
| Hospitals are not to detain a helper or ask them for registration or admission money (unless family); acknowledgement on request; no civil or criminal liability; name voluntary | Read: [2015 road ministry guidelines](https://transport.maharashtra.gov.in/Site/Upload/GR/Gazette%20notification%20regarding%20protection%20of%20Good%20SamaritansMoRTH.pdf) |
| The same protection is in Motor Vehicles Act section 134A and the Good Samaritan Rules 2020 | Seen |
| PM-RAHAT: cashless treatment up to ₹1.5 lakh for up to 7 days | Seen |
| Rah-Veer: ₹25,000 reward per incident, shared between helpers | Seen |

### Insurance

| Fact | Status |
|---|---|
| Cashless decision within 1 hour; discharge approval within 3 hours, with the insurer paying extra charges caused by delay | Read: [IRDAI master circular, May 2024](https://irdai.gov.in/document-detail?documentId=4942918) |
| On death during treatment the insurer must process the claim and get the body released at once | Read: same circular |
| No claim is rejected without the insurer's review committee; a rejection or deduction must cite policy terms; insurer and TPA collect documents from the hospital | Read: same circular |
| After 60 months of continuous cover, no rejection for non-disclosure or misrepresentation unless fraud is established | Read: same circular |
| Pre-existing disease waiting period at most 36 months | Seen: [IRDAI FAQ](https://irdai.gov.in/health-dept) |
| Ombudsman: complain to the insurer first; go if rejected, unhappy or no reply in a month; file within a year; award up to ₹50 lakh; not if the matter is in court or a consumer forum | Read: [Ombudsman Rules, updated 2023](https://www.cioins.co.in/notification/Insurance%20Ombudsman%20Rules,%202017(%20as%20amended%20till%2009.11.2023).pdf) |

### Money and supplies

| Fact | Status |
|---|---|
| Charity hospitals keep 10% of beds free (income under ₹1.8 lakh) and 10% concessional (under ₹3.6 lakh) | Read: [state helpdesk](https://charitymedicalhelpdesk.maharashtra.gov.in/Home/FAQs) |
| MJPJAY with PM-JAY covers all Maharashtra families, ₹5 lakh a year | Read: [district government page](https://zpdharashiv.maharashtra.gov.in/en/scheme/pradhan-mantri-jan-arogya-yojana-and-mahatma-jyotirao-phule-jan-arogya-yojana/), January 2025 |
| PM-JAY also covers everyone aged 70 and above; helpline 14555 | Seen |
| Chief Minister's Relief Fund income limit | Unconfirmed: sources say ₹1 lakh and ₹1.6 lakh |
| Blood bank stock is searchable on [e-RaktKosh](https://eraktkosh.mohfw.gov.in/BLDAHIMS/bloodbank/nearbyBBRed.cnt), though not all banks update it | Seen |

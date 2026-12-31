# ArogyaOne: project context

**Outdated: do not build from this file.** It was replaced by [CONTEXT.md](CONTEXT.md). It describes fixed playbooks, which the project no longer uses.

## Idea

A live rights advocate for a family stuck at a hospital right now. They say what is happening; the app tells them their right, what to say, what to record, who to escalate to, and where money help may come from.

- **For:** demo or competition first. Maharashtra first.
- **Why it differs:** most tools found in research act after the bill or rejection. This acts during the stay.
- **Principle:** urgent answers come from hand-checked playbooks. The AI only picks the playbook and fills in details.

## Core features (new)

| # | Feature | Description |
|---|---|---|
| 1 | Say what's happening | Type or speak the problem; the app picks the matching situation. Buttons as fallback. |
| 2 | Situation playbooks | Discharge held over bill, cashless approval delayed, records refused. Stretch: deposit demanded in an emergency, overcharging. |
| 3 | Your right, with source | One plain sentence plus the law or rule behind it. |
| 4 | Show-the-desk card | Full-screen card to show hospital staff. |
| 5 | Live timer | Counts the time limit (for example, insurer's discharge approval) and prompts the next step. |
| 6 | Evidence log | Time-stamped checklist of what happened, who said it, photos and bills. |
| 7 | Escalation draft and contacts | Ready-to-send complaint, plus the right helpline or office. |
| 8 | Money help | Government schemes, charity-hospital beds, relief funds and NGOs matched to the case. Loans last, no lender promoted. |

## Supporting features

| Feature | Description | State today |
|---|---|---|
| Hindi and Marathi | Voice input and playbook text | New (Hindi first) |
| AI case chat | Follow-up questions | Exists, forgets earlier messages |
| Case list and timeline | Saved history | Exists, signed-in users only |
| Complaint drafting | Letters from templates | Broken in the UI |
| PDF export | Case file to share | Broken |
| Document templates | Ready formats | Broken |
| Emergency rights cards | Quick reference | Static |
| File attachments | Upload bills and reports | AI does not read them |

## Fixes the demo needs

- Let signed-out users use the hospital mode.
- Remove the sample notifications and "Recent Insights".
- Fix or hide the broken buttons on screens the demo passes through.

## Later

- Read the uploaded bill or discharge summary.
- Consent truth-check: the patient explains the surgery back and gaps are flagged.
- Denial pattern map (needs many users first).

## Not doing

- Bill audit and appeal letters as the headline (crowded).
- Legal advice; this gives information and drafts, and the family acts.
- Public deployment with real patient data until login tokens are verified and attachments and export have access checks.

## Facts checked so far

Re-check each before it goes into a playbook.

| Fact | Source and confidence |
|---|---|
| No patient may be detained for unpaid bills (rule 11-M) | Maharashtra Nursing Homes Registration (Amendment) Rules 2021, official gazette |
| A body may not be withheld for unpaid bills (11-L) | Same gazette |
| Basic life support in an emergency regardless of ability to pay (11-J) | Same gazette |
| Records accessible during admission; photocopies on demand (11-Q g) | Same gazette |
| Rates must be displayed (11-Q i) | Same gazette. It does not mention itemised bills |
| Grievance cell hearing within 24 hours if the patient is under treatment (11-B) | Same gazette |
| Insurer: cashless decision in 1 hour, discharge approval in 3 hours | IRDAI circular 2024, via news reports |
| Records within 72 hours of request | 2002 medical ethics regulations, via secondary sources |
| Charitable hospitals reserve 10% free and 10% concessional beds | Search summaries; income limit unconfirmed |
| MJPJAY / PM-JAY and CM Relief Fund: eligibility and helplines | Sources conflict; unconfirmed |

Open: a 2026 draft Clinical Establishments Bill may change the 2021 rules (one opinion article; status unchecked). The app's seed data cites a "Maharashtra Clinical Establishments Act" and the repealed Indian Medical Council Act 1956; both need correcting.

Sources: [2021 rules gazette](https://amc.gov.in/wp-content/uploads/2024/05/THE-MAHARASHTRA-NURSING-HOMES-REGISTRATION-AMENDMENT-RULES-2021.pdf), [IRDAI time limits](https://theprint.in/economy/cashless-claims-within-an-hour-and-discharge-from-hospital-in-3-hours-says-irdais-master-circular/2107998), [charity help desk](https://charitymedicalhelpdesk.maharashtra.gov.in/Home/AboutUs).

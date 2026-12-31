# ArogyaOne: Solution

**A mobile app that stands beside a patient's family during a hospital crisis: what are your rights, what can you do next, and will insurance pay.**

Status: ready for development, 2026-12-31. Full context in one file: [CONTEXT.md](CONTEXT.md). First audience: a competition, starting with a PPT round that presents the full scope. First state: Maharashtra.

---

## 1. Problem

A family in a hospital faces several problems at once, under time pressure:

- **They don't know their rights.** A discharge is held over a bill, records are refused, costs were never explained.
- **They don't know where to get help.** Money, blood, medicines and schemes are scattered across many places.
- **Insurance is opaque.** Approval is delayed, amounts are deducted, claims are rejected with reasons nobody understands.

Most tools found so far help with one of these, usually after the bill or rejection. The family needs help while it is happening.

## 2. Who it is for

| User | Need |
|---|---|
| Family member or attendant (primary) | Fast, plain answers on a phone, often stressed, often not in English |
| Patient | Understand rights, costs and cover |
| Later: hospital help desks, NGOs, social workers | Guide families through the same steps |

## 3. The solution

The family describes the situation once. The app answers from three sides.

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

**The core is an AI case agent, not a set of fixed guides.** It takes any problem in the family's own words, works out what matters, looks up the official sources, plans the next steps, carries them out with the family's approval, and follows up until it is resolved.

| The agent | Example |
|---|---|
| Understands | A voice note in Hindi, a photo of a bill, a rejection letter |
| Finds out | Asks what is missing; reads documents; pulls them from DigiLocker with consent |
| Looks up | Laws, rules, regulator circulars and scheme guidelines, and quotes what it relies on |
| Plans | What to do now, today and this week, and re-plans when something changes |
| Acts | Drafts, calls, shares, fills complaints for the right portal, starts timers |
| Follows up | Checks whether the deadline passed or a reply came, and escalates |
| Anticipates | Raises schemes, rights, contacts and steps the family did not know to ask about |

**Why not a general chatbot?** It can talk through a grievance, but ArogyaOne also grounds answers in ingested laws and past case studies, knows the patient's medical history, finances and saved insurance, holds local contacts and a donor network, and carries the case from grievance to resolution. It is built India-first, with DigiLocker and consent for every document.

---

## 4. USP 1: Patient rights assistance

Advice based on the actual situation, using the patient's details.

| Feature | What it does |
|---|---|
| Situation intake | Takes the problem by voice, text or buttons, then asks only the few questions that matter |
| Any situation | Works from the official texts, so it is not limited to a list. For example: discharge held over a bill, records refused, emergency care or deposit demand, overcharging, consent not explained, body not released |
| Your right, with source | One plain sentence and the law or rule behind it |
| Next steps | Ordered actions: what to do now, today, this week |
| Show-the-desk card | Full-screen card to show hospital staff |
| Live timer | Counts legal or promised time limits and prompts escalation |
| Evidence log | Time-stamped notes, photos, bills, names of staff |
| Escalation ladder | Hospital grievance cell, local supervising authority, medical council, consumer commission, police where relevant |
| Drafts | Ready complaint letters filled from the case file |
| Follow-up chat | Ask questions about your own case |
| Offline | Emergency numbers, and the saved plan and desk card for your case |

**Example:** "They won't discharge my father until we pay." The app shows the rule that a patient may not be detained for unpaid bills, a card for the billing desk, the grievance cell to call, and a complaint draft. It also says the bill is still owed, and moves to money help. This rule comes from rules made under a law that is being replaced; it probably carries over until new rules are made (see section 14).

### Sub-feature: accident bystander mode

A stranger brings an accident victim to hospital and is asked to sign, pay or stay. They are not family and do not need to sign as family. The app gets treatment started, protects the helper, and hands over to the real family.

The helper taps **"I brought someone in"**. No login needed; the desk card works offline.

| Step | What the app does |
|---|---|
| 1. At the desk | Shows and reads aloud, in English, Hindi or Marathi: "I am not a relative. I brought an accident victim. Please start emergency treatment now. Please give me an acknowledgement with the time and place." |
| 2. If refused | One-tap call to 112, and a timed note of who refused |
| 3. Protect the helper | Reminds them: no registration or admission payment, no signing as relative, may leave at once (only an eyewitness is asked for an address), name is optional |
| 4. Belongings | Helper and a staff member list the phone, wallet and ID together, against a signature |
| 5. Hand it to the hospital | Staff take the phone and ID; tracing the family is the job of the hospital and police. Optional: if the lock screen shows an emergency contact, the helper sends them the hospital name and time |
| 6. Family takes over | A messaged family member opens a link to the case (otherwise they start one): cashless accident treatment, insurance, blood and money help |

The road accident protections do not automatically cover other emergencies, such as a fall. There the app still pushes for immediate treatment but does not promise the same protections.

## 5. USP 2: Next best action (new)

"We are stuck. What can our family do right now?" The app finds what is needed and suggests sources, fastest first.

| Need | What the app suggests |
|---|---|
| **Money** | Government schemes (PM-JAY, MJPJAY, ESIC, CGHS), charity-hospital reserved beds (helpline 1800 123 2211), Chief Minister and Prime Minister relief funds, NGOs and trusts, employer support, crowdfunding, and loans as the last option |
| **Blood** | Nearby blood banks with stock (e-RaktKosh), and a ready request message to share with friends and family |
| **Medicines** | Jan Aushadhi stores and generic-name lookup to ask the doctor about, hospital and NGO medicine help |
| **Donors** | Blood: a growing network of verified donors who opt in, plus donor drives and NGOs. Organs: only the official registration and allocation process (NOTTO) |
| **Transport** | Ambulance numbers (108) |
| **Other care** | Government or charity hospitals nearby, second opinion, free-stay shelters for relatives, counselling helplines |

How each suggestion appears:

- Why it fits this case (income, ration card, illness, district).
- Likely eligibility: **likely / maybe / unlikely**, never a promise.
- Documents needed, and a checklist of which the family already has.
- One-tap call, directions or apply link.
- Date the entry was last checked.

A **family task board** lets relatives split the work: one arranges blood, one collects income proof, one visits the trust.

## 6. USP 3: Insurance claim assistance

Covers personal, family floater, company (group) and government scheme cover.

| Stage | Features |
|---|---|
| **Any time** | Add a policy by photo or PDF. Plain summary: sum insured, room rent limit, co-pay, waiting periods, exclusions, TPA contact |
| **Before admission** | "Am I covered?" check, network hospital check, estimated out-of-pocket with the clauses behind it |
| **Cashless** | Pre-approval document checklist, timers for approval and discharge, escalation when the time passes |
| **Reimbursement** | Document checklist, submission deadline reminders, status tracker |
| **Deduction or rejection** | Explains the reason in plain words, compares it with the policy clause, lists missing proof, drafts the appeal |
| **Escalation** | Insurer grievance officer, then Bima Bharosa (IRDAI), then Insurance Ombudsman, then consumer commission. The Ombudsman will not take a matter already before a court or consumer commission, so it comes first |
| **Other issues** | Policy renewal or portability questions, pre-existing disease disputes, TPA delays, employer HR follow-up |

Office and personal policies can be saved in advance, so at the hospital one message about what happened brings back the cover, the claim steps and the best course of action.

Routes differ by cover type. Company policies also go through HR and the TPA. ESIC, CGHS and PM-JAY have their own grievance channels and do not use the insurer route.

---

## 7. How the three work together

One family, one hospital stay. This is also the demo script.

| Moment | What happens | USP |
|---|---|---|
| Admission | Policy is photographed; app shows the room rent limit to watch | 3 |
| Day 3 | Cashless approval is stuck; timer runs, escalation is drafted | 3 |
| Discharge day | Insurer pays part; hospital holds the patient over the rest | 1 |
| Same hour | App matches a scheme, a charity bed provision and NGOs for the gap | 2 |
| After | Deduction is appealed with the evidence already logged | 3, 1 |

The shared **case file** is what makes this one app: a detail entered once is used everywhere.

**Why now:** the discharge-day rule applies today. A new Act has been passed, and the publication of its draft rules for objections is when the ban is likely to be kept or lost (section 15).

## 8. Shared features

- **Patient case file:** patient, hospital, diagnosis as told, costs, insurance, documents, timeline. Several family members can join a case.
- **Document vault:** camera scan of bills, discharge summary, policy, ID; the app reads key fields and the user confirms them.
- **Medical history:** past records built into a proper history (uploads, and ABHA records with consent), used with finances and insurance to choose schemes, claims and next actions. Optional and deletable.
- **Insurance wallet:** office and personal policies kept ready before an emergency.
- **Proactive assistant:** raises what the family may not know about, such as a scheme they fit or a deadline coming up.
- **Contacts:** the desks, officers, helplines, NGOs and donors relevant to the case.
- **Languages:** English, Hindi, Marathi; voice in and read-aloud out.
- **Offline:** emergency numbers, the bystander's desk sentence and saved case plans work without internet.
- **Notifications:** timers, deadlines, claim status reminders.
- **Guest mode:** urgent help without signing up.

## 9. Mobile app screens

| Screen | Purpose |
|---|---|
| Home | One big "What is happening?" button, plus three doors: Rights, Get help, Insurance |
| Situation | Right, desk card, steps, timer |
| Case | Timeline, documents, drafts, family tasks |
| Get help | Needs list and matched sources on a list or map |
| Insurance | Policies, coverage check, claims, rejections |
| Emergency | Offline emergency numbers, helplines and the saved desk card |
| Profile | Language, state, medical history, donor sign-up, privacy, delete my data |

## 10. How it works

**The agent reasons; the sources keep it honest.**

- A right, deadline or eligibility answer must quote an official passage the agent retrieved. A second check confirms the passage supports it.
- If nothing supports it, the app says so and gives a helpline.
- Nothing is sent, filed or shared until the family approves.

**Integrations** ([details](architecture.md)):

| System | For | How |
|---|---|---|
| DigiLocker | Sign-in and documents, with consent | Planned; needs registration as an organisation |
| ABDM (ABHA) | Health records, with consent | Planned; developer sandbox first |
| Bima Bharosa, Insurance Ombudsman | Insurance complaints | Agent prepares the complaint; family submits on the portal |
| Phone | 112 and 108 calls, maps, share, email | Works without approval from anyone |
| Official lists and guidelines | Schemes, hospitals, blood banks, medicine stores | Loaded and refreshed by us; live APIs where one is granted |

**Build:**

| Part | Choice |
|---|---|
| Mobile app | Flutter: camera, voice, location, notifications, offline storage |
| Backend | Reuse the existing FastAPI service, on Google Cloud Run; Supabase for database, files and sign-in; both in Mumbai |
| AI | Sarvam for the demo ([why](model-provider.md)); existing legal search; document reading on the phone where possible ([details](architecture.md)) |
| Knowledge | Official texts and past case studies indexed for search; help sources, contacts and donors as data with a source and date |
| Sign-in | DigiLocker (planned); Google sign-in until registration is granted |

The current React screens are a design reference only; the Flutter app is built fresh.

## 11. Trust, safety and privacy

- Information and drafting help, not legal, medical or financial advice. The family decides and acts.
- No lender, hospital or insurer is promoted or paid for placement.
- Never suggest paying for blood or organs; both are unlawful. Donors are never listed publicly; a donor's contact is shared only when they agree to a request.
- Medical history and finances are used only with consent, for that user's own case.
- Do not share patient details outside the case without clear consent.
- Health and policy documents are encrypted, access-controlled and deletable (build to the Digital Personal Data Protection Act 2023; its main duties are reported to start on 13 May 2027).
- The app never asks for OTPs, passwords or card numbers.
- Always show emergency numbers before any long form.

## 12. What exists today

The current project is a web app (React + FastAPI).

| Part | State |
|---|---|
| AI legal chat and document search | Connected, not tested end to end; chat forgets earlier messages |
| Cases and timeline | Connected, signed-in users only |
| Complaint drafting, templates, PDF export, enforcement tracker | Broken |
| Attachments | Upload only; AI does not read them |
| Hindi and Marathi | Not built |
| Next best action, insurance assistance, mobile app | Not built |

Before real patient data: verify login tokens and add access checks to attachments and export.

## 13. Roadmap

| Phase | Contents |
|---|---|
| **Demo** | The journey in section 7: the agent handling discharge held over a bill (lead), emergency care or deposit demand, records refused, overcharging and one situation chosen on the spot, a small help directory for Mumbai, a simulated DigiLocker step, policy photo to summary, cashless timer, one rejection appeal, English and Hindi |
| **Version 1** | Full Maharashtra source collection and directory, reimbursement tracking, Marathi, family sharing, medical history, donor network |
| **Later** | More states, consent truth-check, insurer rejection patterns, partnerships with NGOs and help desks |

## 14. Risks and open questions

| Risk | Response |
|---|---|
| Three USPs is a lot to build | Present the full scope; build one journey across all three first |
| Appeal letters are already a crowded space | Lead with help during the stay, not after |
| Wrong or stale scheme, NGO or helpline data | Each entry has a source and date; small at first |
| The agent states a wrong right or deadline | Quote the official passage, check it, and say when nothing is found |
| Portals and DigiLocker need approval or offer no API | Show them as planned; hand off to the portal meanwhile |
| e-RaktKosh: no public API found | Link to it; do not promise live stock in the app yet |
| Reading policies wrongly | Show the clause; user confirms; never state cover as certain |
| Rejection explanations, appeal drafts and chat answers may count as legal advice, and the model provider requires a qualified person | Not decided; settle before real users |
| **The rule against holding a patient over an unpaid bill may end when new rules are made.** The 2026 bill repeals the old law and does not itself ban detention, but the 2021 rules probably continue until replaced | Show it as today's rule; watch for the commencement notification and the draft new rules, which must be published for objections, and ask for the ban to be kept; have a lawyer confirm |

Decided: the name is ArogyaOne, the app is built in Flutter, and Mumbai is the demo city. Time is not a constraint on scope for now.

## 15. Facts checked (29 December 2026)

**Read** means the official text itself was read. **Seen** means only search results or a page summary. Re-check before a fact goes into the app.

### Hospital rights in Maharashtra

| Fact | Status |
|---|---|
| Today: a patient may not be detained, or a body withheld, over unpaid bills (rules 11-M, 11-L) | Read: [2021 gazette](https://amc.gov.in/wp-content/uploads/2024/05/THE-MAHARASHTRA-NURSING-HOMES-REGISTRATION-AMENDMENT-RULES-2021.pdf) |
| Today: emergency basic life support regardless of ability to pay; records copies; rates displayed; grievance hearing in 24 hours for a patient under treatment (11-J, 11-Q, 11-B) | Read: same gazette |
| New Clinical Establishments Bill 2026 keeps emergency care regardless of ability to pay, records copies, displayed rates, and adds itemised bill, second opinion and discharge card | Read: [Joint Committee text](https://prsindia.org/files/bills_acts/bills_states/maharashtra/2026/Joint_Committee_Report.pdf) |
| The same bill has **no** ban on detention or withholding a body and **no** grievance time limit (the grievance system is left to later rules) | Read: same text |
| Passed by the Assembly on 16 and Council on 17 December 2026; starts only on a notified date; no assent or notification found | Seen: news reports |

**Will the detention ban survive the new Act?** Probably, for a while. This is our reading, not legal advice.

- Rules made under a repealed and re-enacted law stay in force, unless the new law expressly says otherwise, so far as they do not conflict with it, until new rules replace them. Read: [Maharashtra General Clauses Act, section 25](https://cdnbbsr.s3waas.gov.in/s36a4cbdaedcbda0fa8ddc7ea32073c475/uploads/2025/02/20250210749307506.pdf).
- The new bill says nothing either way about the old rules. It saves registrations, past actions and proceedings.
- A hospital could argue that this is a new law and not a re-enactment, or that the new law has no power that would support a detention ban.
- New rules under the bill must first be published as a draft for objections. That is when the ban is kept or lost.
- Separately, the Bombay High Court is quoted as holding that detaining a patient for an unpaid bill is not allowed. Seen: [legal commentary](https://www.barandbench.com/columns/can-hospitals-hold-patients-hostage-over-unpaid-bills); judgments not read. No ruling on bodies was found.

### Accident helpers (road accidents only)

| Fact | Status |
|---|---|
| Hospitals are not to detain a helper or ask them for registration or admission money (unless they are family); acknowledgement on request; the helper has no civil or criminal liability; name is voluntary | Read: [2015 road ministry guidelines](https://transport.maharashtra.gov.in/Site/Upload/GR/Gazette%20notification%20regarding%20protection%20of%20Good%20SamaritansMoRTH.pdf) |
| The same protection is in law: Motor Vehicles Act section 134A and the Good Samaritan Rules 2020 | Seen: Act and rules not read |
| PM-RAHAT: cashless treatment up to ₹1.5 lakh for up to 7 days | Seen: government press releases |
| Rah-Veer: reward of ₹25,000 per incident, shared between helpers | Seen: government press release |

### Insurance

| Fact | Status |
|---|---|
| Cashless decision within 1 hour; discharge approval within 3 hours, and the insurer pays any extra charge caused by delay | Read: [IRDAI master circular, May 2024](https://irdai.gov.in/document-detail?documentId=4942918) |
| On death during treatment the insurer must process the claim and get the body released at once | Read: same circular |
| No claim is rejected without the insurer's review committee; a rejection or deduction must cite the policy terms; insurer and TPA collect documents from the hospital | Read: same circular |
| After 60 months of continuous cover, no rejection for non-disclosure or misrepresentation unless fraud is established | Read: same circular |
| Pre-existing disease waiting period at most 36 months | Seen: [IRDAI FAQ page](https://irdai.gov.in/health-dept) |
| Ombudsman: complain to the insurer first; go if rejected, unhappy, or no reply in one month; file within one year; award up to ₹50 lakh; not if the matter is in court or a consumer forum | Read: [Ombudsman Rules, updated 2023](https://www.cioins.co.in/notification/Insurance%20Ombudsman%20Rules,%202017(%20as%20amended%20till%2009.11.2023).pdf), rules 14 and 17 |

### Money and supplies

| Fact | Status |
|---|---|
| Charity hospitals keep 10% of beds free (income under ₹1.8 lakh) and 10% concessional (under ₹3.6 lakh) | Read: [state helpdesk](https://charitymedicalhelpdesk.maharashtra.gov.in/Home/FAQs) |
| MJPJAY with PM-JAY covers all Maharashtra families, ₹5 lakh a year | Read: [district government page](https://zpdharashiv.maharashtra.gov.in/en/scheme/pradhan-mantri-jan-arogya-yojana-and-mahatma-jyotirao-phule-jan-arogya-yojana/), dated January 2025 |
| PM-JAY also covers everyone aged 70 and above; helpline 14555 | Seen: helpline not confirmed on an official page |
| Chief Minister's Relief Fund income limit | Unconfirmed: sources say ₹1 lakh and ₹1.6 lakh; official site would not load |
| Blood bank stock is searchable on [e-RaktKosh](https://eraktkosh.mohfw.gov.in/BLDAHIMS/bloodbank/nearbyBBRed.cnt) | Seen: not all banks update it |

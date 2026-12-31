# ArogyaOne: User journeys and screen flows

Companion to [Solution.md](Solution.md). Status: ready for development, 2026-12-31. Facts in card and timer text come from section 15 there.

## Screens

The screens are views of one AI case agent: it chooses the questions, the answer and the next action, so the steps below are examples of its behaviour, not fixed scripts.

**Bottom tabs:** Home, Case, Get help, Insurance. An **Emergency** button sits at the top of every screen. **Demo** marks screens the demo needs.

| ID | Screen | What is on it | Demo |
|---|---|---|---|
| H | Home | "What is happening?" button, three doors, "I brought someone in", the agent's suggestions | Yes |
| S1 | Intake | Speak, type or tap; then a few follow-up questions | Yes |
| S2 | Situation | Your right with source, steps, timer | Yes |
| S3 | Desk card | Full-screen card, read aloud, language switch | Yes |
| C1 | Case timeline | Events, notes, photos, names of staff | Yes |
| C2 | Documents | Scanned bills, policy, ID, discharge papers | Yes |
| C3 | Scan and confirm | Camera, then fields read from the document for the user to correct | Yes |
| C4 | Draft | Complaint or appeal, editable, share or download | Yes |
| C5 | Family tasks | Who is doing what; invite by link | |
| G1 | Needs | Money, blood, medicines, donors, transport, other care | Yes |
| G2 | Matches | Sources with likely / maybe / unlikely | Yes |
| G3 | Source detail | Why it fits, documents, call or directions, last checked | Yes |
| I1 | Policies | Add and list cover | Yes |
| I2 | Policy summary | Sum insured, room rent limit, co-pay, waiting periods, exclusions | Yes |
| I3 | Coverage check | "Am I covered?" and estimated out-of-pocket | |
| I4 | Claim tracker | Stage, documents, timers | Yes |
| I5 | Rejection explainer | Reason in plain words, clause, missing proof, next route | Yes |
| B1 | Helper card | Bystander desk card | |
| B2 | Helper steps | Your protections, 112, belongings list | |
| B3 | Handover | Record of handover, optional message to family | |
| E | Emergency | Offline emergency numbers, helplines and the saved desk card | Yes |
| P | Profile | Language, state, privacy, delete my data | |
| M | Medical history | Records, timeline of conditions, what is shared | |
| D | Donor sign-up | Blood group, area, availability, consent | |

## How the screens connect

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

No sign-up is asked for on the way to S2, S3, B1 or E. A guest case is kept on the phone and moves to the account on sign-up.

## Journey 1: Discharge held over a bill (lead story)

**Who:** a family member at the billing desk. **State:** angry, scared, no money in hand. **Success:** they know the right, have shown it, and have a way to cover the gap.

```mermaid
flowchart LR
    H["H Home"] --> S1["S1 Intake"] --> S2["S2 Situation"]
    S2 --> S3["S3 Desk card"]
    S3 -->|"still held"| C4["C4 Draft"]
    S2 --> G1["G1 Needs"] --> G2["G2 Matches"] --> G3["G3 Source detail"]
```

| Step | Screen | User does | App does |
|---|---|---|---|
| 1 | H | Taps "What is happening?" | Opens intake, mic ready |
| 2 | S1 | Says "They won't let my father go until we pay" | Asks: which hospital, private or government, is the patient well enough to leave, do you have insurance |
| 3 | S2 | Reads | "A patient may not be detained over unpaid bills. The bill is still owed." Source and three steps |
| 4 | S3 | Shows the phone at the desk | Card in the chosen language, read aloud if tapped |
| 5 | S2 | Records the reply and the staff name | Saves to the timeline with the time |
| 6 | S2 | Asks for the grievance cell | Contact, and a 24-hour hearing timer for a patient still under treatment |
| 7 | C4 | Sends the complaint | Fills it from the case; the user edits and sends it themselves |
| 8 | G1 to G3 | Taps "Help me pay" | Schemes, charity beds and NGOs, each with documents needed |

**If it goes wrong**

- **Outside Maharashtra, or a government hospital:** do not show the Maharashtra rule. Say what is not known and show general routes and helplines.
- **Staff threaten or use force:** show 112 first.
- **Insurance has not replied yet:** switch to Journey 2.
- **Body not released after a death:** same flow, handled by the agent in a calmer tone. No money screens until asked.

## Journey 2: Cashless approval or discharge approval is stuck

**Who:** a family member waiting at the insurance desk. **Success:** they know whose turn it is and escalate when the time passes.

```mermaid
flowchart LR
    I1["I1 Policies"] --> C3["C3 Scan and confirm"] --> I2["I2 Policy summary"] --> I4["I4 Claim tracker"]
    I4 -->|"time passed"| C4["C4 Draft"]
```

| Step | Screen | User does | App does |
|---|---|---|---|
| 1 | I1, C3 | Picks a saved policy, or photographs it | Uses the saved cover, or reads the fields for the user to confirm |
| 2 | I2 | Reads the summary | Flags the room rent limit and co-pay, with the clause |
| 3 | I4 | Picks "approval" or "discharge" and enters when the hospital sent the request | Starts a 1-hour or 3-hour timer |
| 4 | I4 | Waits | Notifies when the time passes |
| 5 | C4 | Sends the escalation | Drafts to the insurer and TPA; notes that extra charges from a discharge delay beyond 3 hours are the insurer's cost |

**If it goes wrong**

- **The user does not know when the request was sent:** tell them to ask the insurance desk; do not start a timer on a guess.
- **Company policy:** add HR and the TPA to the draft.
- **PM-JAY, CGHS or ESIC:** different route; do not show these insurer timers.

## Journey 3: Claim rejected or part of it deducted

**Who:** the patient or a relative, days or weeks later. **Success:** they understand why and have filed with the right body.

```mermaid
flowchart LR
    I4["I4 Claim tracker"] --> C3["C3 Scan and confirm"] --> I5["I5 Rejection explainer"] --> C4["C4 Draft"]
    C4 -->|"rejected, unhappy or no reply in one month"| OMB["I5 Ombudsman step"]
```

| Step | Screen | User does | App does |
|---|---|---|---|
| 1 | C3 | Scans the rejection letter | Reads the reason and amounts |
| 2 | I5 | Reads | Plain explanation beside the policy clause; says if the letter cites no clause |
| 3 | I5 | Checks the proof list | Marks what is already in the case and what is missing |
| 4 | C4 | Sends the appeal | Drafts to the insurer's grievance officer |
| 5 | I5 | Returns after the reply, or after a month | Offers Bima Bharosa, then the Ombudsman, with the one-year limit and ₹50 lakh cap |

**If it goes wrong**

- **Rejected for non-disclosure after 60 months of cover:** flag it; only established fraud allows this.
- **A consumer case is already filed:** the Ombudsman route is closed; say so.
- **The reason is unclear to the app:** show the letter's own words and say it is not sure.

## Journey 4: "We can't arrange money or blood"

**Who:** several relatives at once. **Success:** each person has one task.

```mermaid
flowchart LR
    G1["G1 Needs"] --> G2["G2 Matches"] --> G3["G3 Source detail"] --> C5["C5 Family tasks"]
```

| Step | Screen | User does | App does |
|---|---|---|---|
| 1 | G1 | Picks money, blood or both | Asks only what matching needs: income, ration card, age, illness, blood group, area |
| 2 | G2 | Scans the list | Fastest first; loans last |
| 3 | G3 | Opens a source | Why it fits, documents already held and missing, call or directions, date checked |
| 4 | C5 | Assigns it | Sends a join link; the relative sees only this case |

**If it goes wrong**

- **Blood needed:** the agent asks matching opted-in donors; a donor's contact appears only after they agree.
- **No match:** say so and show the scheme helplines and the hospital's social worker.
- **Scheme needs approval at admission:** say it may be too late at this hospital and show what still applies.
- **Blood stock cannot be confirmed:** tell the user to call before travelling.

## Journey 5: A stranger brings an accident victim

**Who:** a helper who wants to leave and not get into trouble. **Success:** treatment starts and the helper walks away clean.

```mermaid
flowchart LR
    H["H Home"] --> B1["B1 Helper card"] --> B2["B2 Helper steps"] --> B3["B3 Handover"]
    B1 -->|"refused"| CALL["Call 112"]
    B3 -->|"family opens link"| C1["C1 Case timeline"]
```

| Step | Screen | Helper does | App does |
|---|---|---|---|
| 1 | B1 | Taps "I brought someone in" and shows the card | Reads it aloud; works offline, no login |
| 2 | B1 | Taps "They refused" if needed | Calls 112 and notes who refused and when |
| 3 | B2 | Reads | No payment, no signing as relative, name optional |
| 4 | B2 | Lists belongings with a staff member | Takes both signatures |
| 5 | B3 | Hands over and leaves | Offers to message an emergency contact if one shows on the lock screen |
| 6 | C1 | Family opens the link | Starts their case with accident treatment and insurance help |

**If it goes wrong**

- **Not a road accident:** still push for emergency treatment; do not promise the road accident protections.
- **The helper is a relative:** leave this flow and go to intake.

## Rules for every screen

- **Offline:** E, B1 and the saved plan and desk card (S3) work without internet. Anything that needs it says so.
- **Not sure:** the app says it does not know and gives a helpline. It never guesses a right or a deadline.
- **Sending:** the app drafts; the user sends.
- **Language:** switch on any card without losing the screen.
- **Privacy:** an invite link shows one case only and can be withdrawn.

## Decided (2026-12-29)

1. Four bottom tabs, with Emergency always at the top.
2. A guest case lives on the phone until sign-up.
3. Family join by link, with no account needed to view.
4. The helper's record stays on the helper's phone unless they share it.

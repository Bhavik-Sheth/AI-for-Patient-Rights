# Hindi wording to check

No native speaker has reviewed any of these.

### Interface (`app/lib/l10n/app_hi.arb`)

| Key | What to check |
|---|---|
| `consentBody`, `consentAgree`, `consentRefuse`, `nothingSent` | What is sent, to whom, and what is removed first. It must not promise more than the English. |
| `writtenByAi`, `aiNotice` | "Information, not legal advice." |
| `couldNotConfirm`, `partialAnswer`, `failureServer`, `failureCutOff` | Must not sound like confirmation or advice. |
| `legalLimit` (कानून में तय समय), `promisedTime` | A legal limit and a promise must be clearly different. |
| `askStart`, `askWhom`, `timePassed`, `dueAt`, `ranOutAt`, `whenItRunsOut`, `timerRanOut` | Timer wording and when it counts from. |
| `checkedOn`, `sourceChecked`, `numberChecked`, `noVerifiedNumber` | "Checked" must not read as approved or certified. |
| `sourceSection` (धारा) | "धारा" reads as a section of a law, and some sources are web pages. |
| `draftWithdrawn`, `draftNewVersion`, `draftBlanks`, `draftBlanksTitle`, `draftBlanksSend` | The warnings before a complaint is sent. |
| `approvedShare`, `approvedCopy`, `approvedDownload`, `eventType` (आपने मंज़ूरी दी) | These go on the evidence log as the user's approval. |
| `quickDischargeHeld`, `quickEmergencyRefused`, `quickRecordsRefused`, `quickOvercharged` | They set the case's situation. "ज़्यादा पैसे लगाए" for Overcharged. |
| `helplineNote` | What each number is for, especially `charity_beds` and `pmjay`. |
| `accountWhy`, `accountSignOutBody`, `accountSignOutUnsaved`, `accountConflictBody` | What leaves the device and what is lost for good. |

### Recorded demo content (`app/assets/fake/*.ndjson`)

These are what the demo shows as rights. Most Hindi predates this work; only `hi_fields` is new.

- Claim `c1`: बिल बाकी होने के कारण अस्पताल मरीज़ को रोक कर नहीं रख सकता।
- Claim `c2`: अस्पताल को लिखित शिकायत का जवाब 24 घंटे के अंदर देना चाहिए।
- Desk card: कृपया मरीज़ को घर जाने दें / बिल अभी बाकी है; हम उसे अलग से चुकाएँगे।
- Draft `f1` (new): the recipient (चिकित्सा अधीक्षक), subject and body.
- Ladder rungs `r1` to `r4`: who, how and when to move up.
- Unconfirmed: मैं किसी स्रोत से इसकी पुष्टि नहीं कर सका, इसलिए अंदाज़ा नहीं लगाऊँगा।

The real backend's own Hindi (desk card and ladder in `outputs.py`) needs the same check.

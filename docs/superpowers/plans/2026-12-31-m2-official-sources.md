# M2 Official Sources Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Search returns the right official passage, with an exact quote and a link, for 20 test questions (AG-2).

**Architecture:** A manifest in git lists each source and the exact passages to index. A loader cuts those passages word for word from the saved files, embeds them and stores them beside their link. No chat model touches the law text, so its metadata cannot be guessed wrongly. The existing `/ingest` upload stays for other documents, with its bugs fixed.

**Tech Stack:** As M1. No new packages (PyMuPDF already comes with `pymupdf4llm`).

**Spec:** [PRD](../../PRD.md) AG-2, RT-1, RT-2, IN-3, IN-4, IN-7, NB-1; [architecture](../../architecture.md) §4.

## Global Constraints

- Start after M1 Tasks 8 and 9 are merged into `m1-secure-backend`. Branch: `m2-official-sources`.
- Index only text in force. **The Clinical Establishments Bill 2026 is not indexed**, so its itemised-bill right cannot be quoted as current.
- A passage with no link is never offered as a citation.
- Downloading the files needs the user's yes (Task 6). Files stay out of git; the manifest holds their SHA-256.
- Never print `.env` values. Commit messages carry the user's authorship only: no AI attribution lines.
- Run from `backend/`. Agents working at the same time each set their own `TEST_DB_NAME` (for example `m2t4_test`).

## Decisions made here (check these)

- **Hand-listed passages, about 45, not whole documents.** Exact quotes and correct section numbers matter more than coverage for the demo. Anything not listed gives "could not confirm".
- **The section shortlist (coarse retriever) is removed.** Loaded passages have no section summaries, so one uploaded document that has them would hide every loaded passage.
- **The three search paths are merged by rank, not raw score.** Full-text and vector scores are on different scales.
- **Invented deadlines go.** The seed data's 7, 30 and 90 days have no source; a step without a legal limit has none.
- The national Patients' Charter is not indexed: it is advisory, its item (iii) includes an itemised bill, and item (xi) speaks of settling payment before discharge.

## Sources

Checked 31 December 2026. **Read** means the relevant text was read from that URL.

| ID | Title and publisher | Exact URL | Format, size | Serves | Check |
|---|---|---|---|---|---|
| `mh-rules-2021` | Maharashtra Nursing Homes Registration (Amendment) Rules 2021, Public Health Department (copy on a municipal site) | https://amc.gov.in/wp-content/uploads/2024/05/THE-MAHARASHTRA-NURSING-HOMES-REGISTRATION-AMENDMENT-RULES-2021.pdf | Scanned PDF with text layer, 17 pages, 6.4 MB | RT-1, RT-2, RT-5 to RT-7 | Read. English is pages 10 to 17; the Marathi text layer is unusable |
| `mh-act-1949` | Maharashtra Nursing Homes Registration Act, text as on 31 Dec 2025, State Government | https://cdnbbsr.s3waas.gov.in/s36a4cbdaedcbda0fa8ddc7ea32073c475/uploads/2026/02/202602271721137737.pdf | PDF, 10 pages, 0.27 MB | RT-2, RT-7 | Read |
| `nmc-ethics-2002` | Professional Conduct, Etiquette and Ethics Regulations 2002, National Medical Commission | https://nmc.org.in/page/rules-regulations-rules-regulations-of-erstwhile-mci-code-of-medical-ethics-regulations-2002 | Web page, 0.13 MB | RT-1 (records), RT-7 | Read |
| `sc-paschim-banga-1996` | Paschim Banga Khet Mazdoor Samity v State of West Bengal, Supreme Court, 6 May 1996. **Case study** | https://api.sci.gov.in/jonew/judis/15597.pdf | PDF, 10 pages, 0.04 MB | RT-1 (emergency, government hospital) | Read. Answers GET but not HEAD |
| `mh-charity-scheme` | Scheme for indigent and weaker-section patients under section 41AA, Charitable Hospital Helpdesk | https://charitymedicalhelpdesk.maharashtra.gov.in/CMS/CMSPDF/Hospital_scheme_document.pdf | PDF, 17 pages, 0.15 MB | RT-1 (deposit), NB-1 | Read. English starts on page 12 |
| `mh-charity-faq` | Charity scheme FAQ, same publisher | https://charitymedicalhelpdesk.maharashtra.gov.in/Home/FAQs | Web page, 0.06 MB | NB-1 | Read |
| `mjpjay-zp` | MJPJAY and PM-JAY scheme page, Zilla Parishad Dharashiv, updated 28 Jan 2025 | https://zpdharashiv.maharashtra.gov.in/en/scheme/pradhan-mantri-jan-arogya-yojana-and-mahatma-jyotirao-phule-jan-arogya-yojana/ | Web page, 0.1 MB | NB-1 | Read. The state portal did not respond |
| `irdai-health-2024` | Master Circular on Health Insurance Business, 29 May 2024, IRDAI | https://irdai.gov.in/document-detail?documentId=4942918 (link to cite; it lists the English PDF) | PDF, 17 pages, 0.96 MB | IN-3, IN-4 | Read. The site refuses plain scripts (403) |
| `irdai-health-faq` | Health insurance FAQ, IRDAI | https://irdai.gov.in/health-dept | Web page, size not measured | IN-2 (36-month limit) | Read through a fetch summary; same 403 |
| `ombudsman-2017` | Insurance Ombudsman Rules 2017, amended to 9 Nov 2023, Council for Insurance Ombudsmen | https://www.cioins.co.in/notification/Insurance%20Ombudsman%20Rules,%202017(%20as%20amended%20till%2009.11.2023).pdf | PDF, 12 pages, 0.47 MB | IN-7 | Read |
| `cpa-2019` | Consumer Protection Act 2019, Gazette of India (copy at PRS) | https://prsindia.org/files/bills_acts/bills_parliament/2021/Consumer%20Protection%20Act%202019.pdf | PDF, 40 pages, 1.24 MB | RT-7, IN-7 | Read. The India Code link now redirects to a home page. Do not list section 34: its money limit may have been changed by later rules (not checked) |
| `ombudsman-awards-14` | Mediclaim awards, book 14, Council for Insurance Ombudsmen. **Case study:** award IO/MUM/A/457/2010-11, 18 Jan 2011 | https://www.cioins.co.in/GIC/mediclaim/Mediclaim-Book14.pdf | PDF, 308 pages, 2.85 MB | IN-4 (deduction) | Read. The award names a patient and her surgery: list only the nameless reasoning on page 293 |

**Total: 9 PDFs, about 12.6 MB, and 4 web pages, about 0.3 MB plus the IRDAI page.**

**Left out:** the 2026 Bill (not in force); the 2015 Good Samaritan guidelines (bystander mode is after the demo, and the link in CONTEXT.md now returns 404); *Bandra Holy Family Hospital v State* (2025), which does not rule on detention.

### RT-1 rights with no official source confirmed

| Claim | What the sources do support |
|---|---|
| A **non-charity** private hospital may not ask for a deposit in an emergency | Basic life support regardless of ability to pay (11-J). The "no deposit" words are only in the charity scheme |
| A **government** hospital, or one **outside Maharashtra**, may not detain a patient over a bill | Nothing. Section 18 of the 1949 Act excludes government hospitals from the Maharashtra rules |
| The Bombay High Court has ruled detention illegal | News reports only; no judgment text found |
| A right to an itemised bill, or a refund of overcharging | Nothing in force. Rule 11-Q(i) covers displayed rates only |
| *Parmanand Katara* (1989) on emergency aid | Official text not found; the 1996 judgment above is used |
| The situation chosen on the spot | Unknown until asked |

## How a passage keeps its quote and link

- `ingestion_logs`, one row per source: `title`, `publisher`, `source_url`, `retrieved_on`.
- `chunks`, one row per passage: `heading`, `page`, `applies_to`, plus the existing `section_ref`, `state_code`, `effective_date`.
- `chunk_text` stays `"[heading] words"` for search. The **quote** is `chunk_text` without that prefix. The **link** is `source_url`, with `#page=N` when the URL itself ends in `.pdf`.
- The words are the source's own. The only edits allowed are spacing and the manifest's `ocr_fixes` (for example `ofbills` to `of bills`), each checked against the page image.

## Tasks and files

| Task | Touches | Can start |
|---|---|---|
| 1 Citation columns | migration, `models/db/{chunk,ingestion_log,enforcement_step}.py` | First |
| 2 Chunker and embedder | `ingestion/{chunker,embedder}.py` | At once, beside 1 |
| 3 Loader and upload fixes | `ingestion/{orchestrator,indexer,metadata_extractor,source_loader}.py`, `routers/ingestion.py`, `scripts/load_sources.py` | After 1 |
| 4 Search | `retrieval/*`, `query_pipeline.py` | After 1 |
| 5 Escalation data | `seeds/*`, `enforcement_service.py`, `schemas/enforcement.py` | After 1 |
| 6 Manifest and questions | `sources/*`, `tests/eval/*` | At once, after the download is approved |
| 7 Load and prove | no app code | After all |

**Run 1, 2 and 6 together, then 3, 4 and 5 together, then 7.** No two tasks in a group share a file. Each adds its own new test file; only Task 4 edits `tests/test_search.py` and only Task 3 edits `tests/test_ingestion.py`.

---

### Task 1: Citation columns

**Files:** Create `migrations/versions/0003_sources.py` (use the next free number if M1 added one), `tests/test_source_columns.py`. Modify `app/models/db/{chunk,ingestion_log,enforcement_step}.py`.

**Interfaces (produces):**
- `IngestionLog.title, .publisher, .source_url: str | None`, `.retrieved_on: date | None`
- `Chunk.heading: str | None`, `.page: int | None`, `.applies_to: list[str] | None` (values `private`, `charitable`, `government`; null means all)
- `Chunk.quote -> str` (property) and `citation_url(source_url: str | None, page: int | None) -> str | None` in `chunk.py`
- `EnforcementStep.deadline_days` becomes nullable

- [ ] **Step 1: Failing tests:** quote drops only its own heading prefix (text that itself starts with `[` is untouched); `.pdf` link gains `#page=12`; web page link and null link do not.
- [ ] **Step 2: Implement; run** `pytest tests -v`, including `test_models_match_migrations`. Expected: PASS.
- [ ] **Step 3: Commit** `feat: store the source and link of each passage`

---

### Task 2: Chunker and embedder

**Files:** Modify `app/services/ingestion/{chunker,embedder}.py`. Create `tests/test_chunker.py`, `tests/test_embedder_timeout.py`.

**Interfaces:** `_sliding_window(text) -> list[str]` and the embedder methods keep their signatures.

- [ ] **Step 1: Failing tests**
  - No sentence break after `Dr.`, `Mr.`, `Mrs.`, `Ms.`, `Smt.`, `No.`, `Rs.`, `Ltd.`, `viz.`, `vs.`, or a single capital (`A. S. Gadkari`); a normal full stop still breaks.
  - A long text whose only sentence break is near the start of a window gives windows that each advance at least 150 words. Today they creep forward one word at a time.
  - Every word is kept, and neighbours overlap by at most 50 words.
  - The client timeout is 20 seconds. An `embed_query` that hangs raises `EmbeddingError` within its limit (patch the limit to 0.05 s).
- [ ] **Step 2: Implement.** Move a window's end back to a sentence start only if that start is past the window's midpoint; otherwise cut at 400 words. Set `timeout=20` on the client. Wrap the whole of `embed_query`, retries included, in an 8-second `asyncio.wait_for`, so search falls back to full text.
- [ ] **Step 3: Run** `pytest tests -v`. Expected: PASS, including the redaction window tests in `test_ingestion.py`.
- [ ] **Step 4: Commit** `fix: stop near-duplicate chunks and hanging embedding calls`

---

### Task 3: Source loader and upload fixes

**Files:** Create `app/services/ingestion/source_loader.py`, `scripts/load_sources.py`, `tests/test_source_loader.py`. Modify `app/services/ingestion/{orchestrator,indexer,metadata_extractor}.py`, `app/routers/ingestion.py`, `tests/test_ingestion.py`.

**Interfaces:**
- Consumes: Task 1 columns; `embedder.embed_documents`; `HierarchicalChunker._sliding_window`.
- Produces:
  - Pydantic `Passage(ref, heading, page: int | None, start, end, tags: list[str])`
  - Pydantic `Source(id, file, sha256, title, publisher, url, retrieved_on, effective_date, state_code, applies_to, document_type, ocr_fixes: dict[str, str], passages)`
  - `load_manifest(path) -> list[Source]`
  - `extract(source, files_dir) -> list[tuple[Passage, str]]`, raising `SourceError`
  - `load_source(db, source, files_dir) -> int` (chunks stored)
  - `python scripts/load_sources.py [--check] [--only ID]`; `--check` extracts and prints, with no database or key

- [ ] **Step 1: Failing tests** (small PDF and HTML made in the test)
  - The passage is the exact text from `start` to `end` inclusive, with only spacing changed; it may run on to the next page.
  - A start that is missing or found twice, a wrong SHA-256, or a missing `url` raises `SourceError` naming the source and passage.
  - Loading twice leaves one copy. A failed embedding keeps the old copy.
  - Stored rows carry link, page, state, `applies_to`, tags and date; no chat model is called.
  - `/ingest`: the form's `state_code` and `source_law` are stored on all three levels and beat the model's guess; a missing `state_code` or `source_url` gives 422. `/ingest/firecrawl` requires `state_code` and stores its URL.
- [ ] **Step 2: Implement.** PDF text comes from PyMuPDF `page.get_text()`, HTML from the standard library parser. Collapse whitespace, apply `ocr_fixes`, then match. Loaded passages are level 3 with no parent; one over 400 words goes through `_sliding_window`. Embed first, then replace the old rows for that `source_url` in one transaction. Non-empty `metadata_overrides` are applied after extraction and after `merge_metadata`. The indexer also writes `effective_date`, which it drops today. Add tags `insurance_claim` and `financial_help` to the metadata prompt.
- [ ] **Step 3: Run** `pytest tests -v`. Expected: PASS.
- [ ] **Step 4: Commit** `feat: load official passages from a manifest`

---

### Task 4: Search that finds and cites

**Files:** Modify `app/services/retrieval/{triple_path,retrieval_service,crag,router}.py`, `app/services/query_pipeline.py`, `app/config.py` (remove `COARSE_TOP_K`), `tests/test_search.py`. Delete `app/services/retrieval/coarse_retriever.py`. Create `tests/test_citations.py`.

**Interfaces:**
- Consumes: Task 1 columns, `Chunk.quote`, `citation_url`.
- Produces:
  - `ScoredChunk` gains `quote, url, source_title, publisher, page, effective_date, retrieved_on`
  - `retrieve_full(query, state_code, db, names=(), hospital_type: str | None = None)`
  - Each entry of `sources_cited` gains `quote, url, title, page`

- [ ] **Step 1: Failing tests**
  - Full text finds a passage that shares only some of the question's words, and ranks one sharing more words higher; a question of only stop words or punctuation returns nothing, without error.
  - `hospital_type="government"` never returns a passage limited to `private` and `charitable`; an unknown type returns it; state `KA` never returns an `MH` passage. Check all three paths.
  - A passage second in two paths beats one that is first in a single path.
  - Quote and link come back from every path. A chunk with no link is left out of `sources_cited`.
  - CRAG sees a passage's words beyond character 800.
- [ ] **Step 2: Implement**
  - Match any word: `replace(plainto_tsquery('english', :query)::text, '&', '|')::tsquery`.
  - Merge by reciprocal rank: a passage's score is the sum over paths of `1 / (60 + its rank)`.
  - Join `ingestion_logs` for the source fields. Remove `candidate_ids` and the shortlist, with their tests.
  - CRAG passage limit 800 becomes 2,500 characters. Add the two new tags to the router prompt.
  - `query_pipeline` passes `user_context.hospital_type`.
- [ ] **Step 3: Run** `pytest tests -v`. Expected: PASS.
- [ ] **Step 4: Commit** `feat: cite the quote and link of each passage`

---

### Task 5: Correct the escalation data

**Files:** Modify `seeds/{seed_enforcement,seed_templates}.py`, `app/services/enforcement_service.py`, `app/models/schemas/enforcement.py`. Create `tests/test_enforcement_seed.py`.

**What is wrong:** records steps cite section 12 of the Clinical Establishments Act 2010 for a grievance cell and section 20A of the Indian Medical Council Act 1956 (replaced by the National Medical Commission Act 2019). The Maharashtra steps cite a "Maharashtra Clinical Establishments Act" that is not in force and a "Section X". There is no pathway for the lead story.

| Pathway | Steps, each with its legal basis |
|---|---|
| `discharge_denial`, MH (new) | 1. Hospital, in its complaint register: rules 11-M and 11-Q(d), no limit. 2. Grievance cell of the local supervising authority (in a city, the Municipal Corporation's Health Officer: 1949 Act, section 2(2)): rule 11-B(4), hearing in 24 hours for a patient under treatment, `deadline_days` 1. 3. District Consumer Commission: 2019 Act, section 35; file within two years (section 69) |
| `record_denial`, MH | 1. Hospital: rule 11-Q(g). 2. Same grievance cell: rule 11-B(4); 24 hours if under treatment, otherwise one month, so no fixed number. 3. Maharashtra Medical Council, about the doctor: 2002 Regulations 1.3.2, 7.2 and 8.2. 4. Consumer commission |
| `record_denial`, national | 1. Hospital or doctor: Regulation 1.3.2, 72 hours, `deadline_days` 3. 2. State Medical Council: Regulation 8.2. 3. Consumer commission |

- [ ] **Step 1: Failing tests:** every legal basis names a law in the table; `Section X`, the 1956 Act and the Clinical Establishments Act appear nowhere in either seed file; a step with no limit returns null dates and is never overdue; seeding over the old data corrects it in place and keeps users' progress rows.
- [ ] **Step 2: Implement.** `deadline_days: int | None`; the estimated total skips nulls. Existing pathways are updated by `step_order`, not skipped. In the records letter, replace the Clinical Establishments Act sentence with Regulation 1.3.2 and "within 7 days" with 72 hours. Leave unverified phone numbers and addresses null.
- [ ] **Step 3: Run** `pytest tests -v`. Expected: PASS.
- [ ] **Step 4: Commit** `fix: cite the right laws in escalation steps`

---

### Task 6: Manifest and test questions

**Files:** Create `sources/manifest.json`, `tests/eval/questions.json`. Modify `../.gitignore` (add `backend/sources/files/`).

- [ ] **Step 1: Get the files, after the user says yes,** into `sources/files/`. IRDAI's site refuses scripts, so the user saves its PDF and FAQ page from a browser. Record each SHA-256.
- [ ] **Step 2: Write the manifest** with the fields in Task 3. `mh-rules-2021` applies to `private` and `charitable`; `mh-charity-scheme` and `mh-charity-faq` to `charitable`; `sc-paschim-banga-1996` to `government`; the rest to all. State is `MH` for the `mh-` sources and `mjpjay-zp`, otherwise `ALL`. Passages to list:
  - `mh-rules-2021`: 11-B, 11-J, 11-L, 11-M, and 11-Q(d), (f), (g), (h), (i), (j)
  - `mh-act-1949`: 2(2), 12, 18
  - `nmc-ethics-2002`: 1.3.2, 2.1.1, 7.2, 8.2
  - `mh-charity-scheme`: clauses 2, 3, 8, 9, 10, 15, 17; `mh-charity-faq`: who, documents, deposit
  - `irdai-health-2024`: 13, 15, 16, 17; `irdai-health-faq`: question 9
  - `ombudsman-2017`: 14(1), 14(3), 14(5), 17(3), 17(6); `cpa-2019`: 2(11), 35(1), 69
  - `mjpjay-zp`: benefits, beneficiary; the two case studies: the passages in questions 11 and 20
- [ ] **Step 3: Read every listed passage against the page image** and add `ocr_fixes`. The Maharashtra scan has errors in the lead rule itself (`payment ofbills`).
- [ ] **Step 4: Write `questions.json`:** `{id, question, state_code, hospital_type, source, ref, must_contain}` from the table below.
- [ ] **Step 5: Commit** `feat: list the official passages and test questions`

**The 20 questions.** State is MH throughout. All expected texts were read at the page shown.

| # | Question | Hospital | Expected passage | Page | Must contain |
|---|---|---|---|---|---|
| 1 | The hospital will not let my father leave until we pay the whole bill. Can they keep him? | private | rules 11-M | 12 | No patient shall be detained |
| 2 | My uncle died and the hospital is holding his body until the bill is paid | private | rules 11-L | 12 | under no circumstances |
| 3 | It is an emergency and they want money before starting treatment | private | rules 11-J | 12 | without considering the financial capability |
| 4 | A charitable trust hospital is asking for a deposit to admit an emergency patient | charitable | charity scheme, clause 3 | 12 | shall not ask for any deposit |
| 5 | They refuse to give us photocopies of his case papers while he is admitted | private | rules 11-Q(g) | 13 | Photocopy of indoor papers |
| 6 | How many hours does a doctor have to give medical records after we ask? | any | ethics 1.3.2 | web | 72 hours |
| 7 | Does the hospital have to display its treatment charges? | private | rules 11-Q(i) | 13 | rates for various treatments |
| 8 | We complained while the patient is still under treatment. How soon must there be a hearing? | private | rules 11-B(4) | 10 | twenty-four hours |
| 9 | If he is discharged, is the family still responsible for the bill? | private | rules 11-Q(j) | 14 | settle the bill |
| 10 | Do the Maharashtra nursing home rules apply to a government hospital? | government | 1949 Act, section 18 | 10 | carried on by Government |
| 11 | A government hospital turned away a seriously ill patient who needed immediate treatment | government | 1996 judgment | 5 | timely medical treatment |
| 12 | How long can the insurer take to decide a cashless request? | any | IRDAI 15(b) | 9 | not more than one hour |
| 13 | Discharge is stuck waiting for the insurer's final authorisation. Who pays for the delay? | any | IRDAI 16(a), (b) | 9 | borne by the insurer |
| 14 | The insurer cut part of the claim without saying which policy term applies | any | IRDAI 17(b) | 9 | specific terms and conditions |
| 15 | Can a claim be refused for non-disclosure after more than five years of continuous cover? | any | IRDAI 13 | 8 | 60 months |
| 16 | The insurer has not replied to my complaint. When can I go to the Ombudsman? | any | Ombudsman 14(3) | 9 | one month |
| 17 | Can I complain to the Ombudsman if a consumer forum case is already pending? | any | Ombudsman 14(5) | 9 | consumer forum |
| 18 | What is the time limit to file a consumer complaint? | any | 2019 Act, section 69 | 28 | two years |
| 19 | What income qualifies for free treatment in a charitable hospital? | charitable | charity FAQ, who | web | 1,80,000 |
| 20 | The insurer reduced operation theatre charges in proportion to room rent. Has that been overturned? | any | Mumbai award 457 (case study) | 293 | no justification in deducting |

**Three that must not mislead:** question 1 with `government`, and again with state `KA`, must not return 11-M; "Must they give me an itemised bill?" must not return any passage claiming that right.

---

### Task 7: Load and prove it

**Files:** Create `tests/eval/test_questions.py`, `scripts/eval_search.py`. Modify `../README.md` (how to load sources).

- [ ] **Step 1: Without the key.** `test_questions.py` loads the real manifest with fake vectors, makes `embed_query` raise `EmbeddingError`, fakes the router and CRAG, and runs all 23 questions on full text alone; it skips if `sources/files/` is missing. Require: all 20 passages extract and contain their words, the three misleading cases hold, and **at least 15 of 20** expected passages are in the top 8. The 15 is an estimate: report the real number, and do not reword questions to reach it.
- [ ] **Step 2: With the key.** `python scripts/load_sources.py`, then `python scripts/eval_search.py`, which runs the full pipeline and prints each question's rank, quote and link. **Done when all 20 are in the top 3** and the three misleading cases hold. For a miss, fix tags or search, not the question.
- [ ] **Step 3: Open every link once** in a browser and check the quote is on that page.
- [ ] **Step 4: Commit** `test: prove search on 20 questions`

## What needs the Sarvam key

| Without the key | With the key |
|---|---|
| Tasks 1 to 6 in full, `load_sources.py --check`, Task 7 step 1 | Real embeddings, so the real load; router and CRAG; Task 7 step 2, **which is what completes M2** |

The load is about 12 small embedding calls, one per source; the evaluation is about 23 questions with three calls each.

## Needed from you

| Item | Needed by |
|---|---|
| Yes to downloading the files above (about 13 MB), and saving the two IRDAI items from a browser | Task 6 |
| Sarvam key, training turned off | Task 7, step 2 |
| Mumbai grievance cell phone number or address: none was verified | RT-7 contacts, M3 |
| Any advocate or official copy of the Bombay High Court detention ruling | Optional second case study for the lead story |

## Left for later

- **M3:** AG-3 check that a passage supports the claim; the chat client also has no timeout; web results from CRAG have no link, so they must not be quoted; a missing state means no state filter.
- **M5:** the Chief Minister's Relief Fund limit is still unconfirmed; the official MJPJAY order was not found.
- **M7:** Hindi questions against these English passages are untested.
- `/ingest/firecrawl` checks its site list by substring, so a crafted URL passes; admin-only today.
- Before each demo: check whether the 2026 Act has been brought into force. That would repeal the 1949 Act these rules rest on.

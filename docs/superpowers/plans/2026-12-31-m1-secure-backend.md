# M1 Secure Backend Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The existing FastAPI backend runs on Postgres alone (plus a file store), only a case's owner can touch it, and patient details are kept out of logs and model calls.

**Architecture:** Keep the single FastAPI service. Supabase tokens are verified against the project's public keys, one ownership helper guards every case route, pgvector replaces Qdrant, and one Sarvam client replaces NIM and Groq with redaction built into it.

**Tech Stack:** Python 3.13, FastAPI, SQLAlchemy 2 (asyncpg), Alembic, Postgres 16 with pgvector, MinIO, PyJWT, OpenAI SDK against Sarvam, pytest + pytest-asyncio.

**Spec:** [docs/PRD.md](../../PRD.md) (milestone M1: Q-3, Q-4, Q-5) and [docs/architecture.md](../../architecture.md) §8 and §12.

## Global Constraints

- Q-3: "Only people on a case can read it, its files or exports". A non-owner gets 404, a caller with no token gets 401.
- Q-4: "Login tokens are verified; no patient details in logs". Hosting and encryption are deployment work, not part of this plan.
- Q-5: "Names, phone and policy numbers are removed before model calls"; placeholders are restored afterwards.
- Chat model `sarvam-105b`; embeddings `embeddinggemma-2`, 768 dimensions; base URL `https://api.sarvam.ai/v2`.
- Keys live in `backend/.env`, never in git. Made-up data only.
- Work on a branch (`m1-secure-backend`), not `main`. Commit messages carry the user's authorship only: no AI attribution lines.
- Run every command from `backend/`, with Docker Desktop running: `docker compose up -d postgres minio`.

## Review Focus

1. An uploaded file is bigger than the size the app declared (a presigned PUT does not limit it): confirm rejects it. (Task 3)
2. A filename like `../../x.pdf`: stored under that case's own folder. (Task 3)
3. Phone numbers typed with spaces, `+91`, or Devanagari digits: redacted. (Task 6)
4. A Maharashtra question whose answer is a central law tagged `ALL`: still found. (Task 8)
5. A document re-uploaded after a failed ingestion: ingested, not skipped. (Task 8)

## What is broken today (found while planning, beyond architecture.md §8)

| Problem | Task |
|---|---|
| `alembic upgrade head` fails on an empty database: two migrations create the same tables | 1 |
| Router, metadata and graph prompts have unescaped braces, so `.format` raises: search returns nothing and ingestion fails | 7 |
| Attachment and export paths are doubled (`/api/v1/cases/cases/...`), so the web app cannot reach them | 3 |
| An anonymous `/query` can write into any case by ID | 3 |
| Any user's question text is auto-saved as a wiki title that anyone can list | 4 |
| PDF export renders user text unescaped and lets WeasyPrint load `file://` URLs | 5 |

## Decisions made here (check these)

- `POST /query` requires sign-in. Guest chat returns in M3 as `POST /agent`.
- Ingestion and wiki review are limited to user IDs listed in `ADMIN_USER_IDS`. Empty means nobody.
- The automatic wiki write is removed.
- The five old migrations are replaced by one baseline. No data needs keeping.
- No vector index: exact search is fast enough at demo size.
- No Claude fallback yet. If Sarvam fails, calls fail cleanly.
- Redaction finds phones, emails, ID numbers, names already on file and names with a title (Mr, Dr, Shri). A name typed freely that is not on file **will still reach the model**.

---

### Task 1: Test harness and one working migration

**Files:**
- Create: `pytest.ini`, `tests/conftest.py`, `tests/test_schema.py`, `migrations/versions/0001_baseline.py`
- Delete: the five files in `migrations/versions/`
- Modify: `requirements.txt` (add `pytest`, `pytest-asyncio`, `jinja2`, `email-validator`), `app/models/db/chunk.py` (declare its two indexes)

**Interfaces:**
- Produces fixtures: `client` (`httpx.AsyncClient` over `ASGITransport(app)`), `db` (`AsyncSession`), and an autouse fixture that truncates all tables between tests.

- [ ] **Step 1: Write the harness.** `conftest.py` sets `os.environ["POSTGRES_DB"] = "arogyaone_test"` before importing anything from `app`. A session fixture drops and recreates that database (connect to `postgres` with asyncpg), then runs `alembic upgrade head` as a subprocess, so migrations are what build the test schema. `pytest.ini` sets `asyncio_mode = auto`, `asyncio_default_fixture_loop_scope = session`, `asyncio_default_test_loop_scope = session`, `pythonpath = .`.
- [ ] **Step 2: Write the failing tests**

```python
async def test_health(client):
    assert (await client.get("/health")).json() == {"status": "ok"}

def test_models_match_migrations():
    result = subprocess.run([sys.executable, "-m", "alembic", "check"], capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr
```

- [ ] **Step 3: Install and run.** `.\venv\Scripts\python.exe -m pip install -r requirements.txt`, then `.\venv\Scripts\python.exe -m pytest tests -v`. Expected: the session fixture fails with "relation already exists". If it fails on the password instead, set `POSTGRES_PASSWORD` in `.env` to the value in `docker-compose.yml`.
- [ ] **Step 4: Replace the migrations.** Delete the five revisions. Add `Index("ix_chunks_text_ts", ..., postgresql_using="gin")` and `Index("ix_chunks_level", ...)` to `Chunk.__table_args__`. Autogenerate against the empty test database with `--rev-id 0001_baseline`; then add `op.execute("CREATE EXTENSION IF NOT EXISTS vector")` as the first line of `upgrade()` and `import pgvector.sqlalchemy`.
- [ ] **Step 5: Run the tests.** Expected: 2 passed.
- [ ] **Step 6: Check the dev database.** `docker compose exec postgres psql -U arogyaone -d arogyaone -c "\dt"`. If it lists tables, stop and ask the user before dropping them. Otherwise run `alembic upgrade head`.
- [ ] **Step 7: Commit** `test: add test harness and a single baseline migration`

---

### Task 2: Verify Supabase tokens

**Files:**
- Modify: `app/dependencies.py`, `app/config.py` (add `SUPABASE_URL: str = ""`, remove the two `CLERK_*`), `tests/conftest.py`
- Test: `tests/test_auth.py`

**Interfaces:**
- Produces: `signing_key(token: str) -> Any` (wraps `jwt.PyJWKClient(f"{SUPABASE_URL}/auth/v1/.well-known/jwks.json")`); `require_auth` as today, which now also inserts the `user_profiles` row if missing.
- Produces fixtures: `make_token(sub: str, **claim_overrides) -> str` (ES256 with a key generated in the test; an override of `None` omits the claim) and `auth(sub) -> dict` headers. An autouse fixture monkeypatches `app.dependencies.signing_key` to return the matching public key.

- [ ] **Step 1: Write the failing tests**

```python
ME = "/api/v1/users/me"

async def test_valid_token(client, auth):
    r = await client.get(ME, headers=auth("user-a"))
    assert r.status_code == 200 and r.json()["user_id"] == "user-a"

@pytest.mark.parametrize("overrides", [
    {"exp": 0}, {"aud": "anon"}, {"iss": "https://evil.example/auth/v1"},
    {"role": "anon"}, {"is_anonymous": True}, {"sub": None},
])
async def test_bad_claims_rejected(client, make_token, overrides):
    r = await client.get(ME, headers={"Authorization": f"Bearer {make_token('user-a', **overrides)}"})
    assert r.status_code == 401

async def test_other_key_rejected(client):
    ...  # token signed with a second ES256 key -> 401

async def test_hs256_and_unsigned_rejected(client):
    ...  # jwt.encode(claims, "x" * 32, "HS256") and algorithm "none" -> 401 each

async def test_first_call_of_a_new_user_can_create_a_case(client, auth):
    r = await client.post("/api/v1/cases", json={"name": "n", "state_code": "MH"}, headers=auth("new-user"))
    assert r.status_code == 200
```

- [ ] **Step 2: Run.** `pytest tests/test_auth.py -v`. Expected: FAIL (bad tokens are accepted).
- [ ] **Step 3: Implement.** Algorithms `["ES256", "RS256"]`, audience `"authenticated"`, issuer `f"{SUPABASE_URL}/auth/v1"`, require `exp, sub, aud, iss`, role must be `authenticated`, reject `is_anonymous`. Call `signing_key` through `asyncio.to_thread`. An empty `SUPABASE_URL` rejects every token. The 401 detail never repeats the exception. The profile insert is `ON CONFLICT DO NOTHING`.
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Commit** `feat: verify Supabase tokens`

The Supabase project must use asymmetric signing keys (ES256 or RS256); a legacy HS256 project publishes no public key.

---

### Task 3: Only the owner can touch a case

**Files:**
- Create: `app/access.py`
- Modify: `app/routers/{cases,attachments,export,drafts,enforcement,suggested_actions,query}.py`, `app/main.py`, `app/services/{case_service,attachment_service,storage_service}.py`
- Delete: `app/middleware/rate_limiter.py` (a no-op, unused once `/query` needs sign-in)
- Test: `tests/test_access.py`, `tests/test_attachments.py`

**Interfaces:**
- Produces: `async def owned_case(db, case_id: str, user_id: str) -> Case` (404 otherwise); `async def case_owner(case_id, user=Depends(require_auth), db=Depends(get_db)) -> Case` for routes with `{case_id}`.
- Produces: `storage_service.object_size(bucket, key) -> int | None`, replacing `object_exists`.
- Produces fixture: `case_of_a -> str`, the ID of a case created through the API by `user-a`.

- [ ] **Step 1: Write the failing tests.** `SWEEP` lists `(method, path)` for every route with `{case_id}`, using single `/cases` paths, including `suggest-actions` and `acknowledge` under `/api/v1/cases/{case_id}/`.

```python
@pytest.mark.parametrize("method,path", SWEEP)
async def test_other_user_gets_404(client, auth, case_of_a, method, path):
    url = path.format(case_id=case_of_a, attachment_id="x", draft_id="x", step_id="x")
    r = await client.request(method, url, json={}, headers=auth("user-b"))
    assert r.status_code == 404
    assert r.json()["detail"] == "Case not found"

@pytest.mark.parametrize("method,path", SWEEP)
async def test_no_token_gets_401(client, case_of_a, method, path): ...

def test_sweep_covers_every_case_route():
    paths = app.openapi()["paths"]
    assert {(m.upper(), p) for p, ops in paths.items() if "{case_id}" in p for m in ops} == set(SWEEP)

@pytest.mark.parametrize("path,body", [
    ("/api/v1/enforce", {"grievance_type": "billing", "state_code": "MH"}),
    ("/api/v1/draft-complaint", {"template_id": "x"}),
    ("/api/v1/query", {"query": "q", "state_code": "MH"}),
])
async def test_case_id_in_body(client, auth, case_of_a, path, body):
    b = {**body, "case_id": case_of_a}
    r = await client.post(path, json=b, headers=auth("user-b"))
    assert r.status_code == 404 and r.json()["detail"] == "Case not found"
    assert (await client.post(path, json=b)).status_code == 401
```

In `test_attachments.py`, with storage calls monkeypatched:

```python
async def test_confirm_rejects_oversize_upload(...):
    # declare 100 bytes, object_size returns 10 * 1024 * 1024 + 1
    assert r.status_code == 413   # and delete_object was called

async def test_filename_cannot_leave_the_case_folder(...):
    # original_filename="../../other/x.pdf"
    assert r.json()["storage_key"] == f"cases/{case}/attachments/{r.json()['attachment_id']}/x.pdf"
```

- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement.** Drop the router-level `prefix="/cases"` in attachments and export; mount `suggested_actions` under `{API}/cases`. Every `{case_id}` route depends on `case_owner`; the three body-based routes call `owned_case` before anything else. `get_or_create_case` takes a required `user_id` and raises 404 for a case that is not theirs instead of silently making a new one. `confirm_upload` stores the real size, deletes and rejects objects over `MAX_FILE_SIZE` or the case total. Keep only the basename of an uploaded filename.
- [ ] **Step 4: Run** `pytest tests -v`. Expected: PASS.
- [ ] **Step 5: Commit** `fix: require case ownership on every case route`

---

### Task 4: Admin routes and the wiki leak

**Files:**
- Modify: `app/dependencies.py`, `app/config.py` (`ADMIN_USER_IDS: str = ""`, comma-separated), `app/routers/{ingestion,wiki}.py`, `app/services/query_pipeline.py`
- Delete: `app/services/wiki_service.py`
- Test: `tests/test_admin.py`

**Interfaces:**
- Produces: `async def require_admin(user=Depends(require_auth)) -> UserAuth` (403 if not listed).

- [ ] **Step 1: Write the failing tests.** For `POST /api/v1/ingest`, `GET /api/v1/ingest/jobs`, `POST /api/v1/ingest/firecrawl`, `PATCH /api/v1/wiki/entries/{id}`: 401 with no token, 403 for a normal user. Then:

```python
async def test_unreviewed_wiki_entries_are_hidden(client, auth, unreviewed_entry):
    listed = await client.get("/api/v1/wiki/entries?reviewed=false", headers=auth("user-a"))
    assert listed.status_code == 403
    assert (await client.get(f"/api/v1/wiki/entries/{unreviewed_entry}")).status_code == 404
```

- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement.** Reviewed entries stay public; anything unreviewed needs admin. Remove step 7 (the wiki write) from `query_pipeline`.
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Commit** `fix: restrict ingestion and wiki review to admins`

---

### Task 5: Logs, CORS and a safe PDF export

**Files:**
- Modify: `app/database.py`, `app/main.py`, `app/config.py` (`CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"`), `app/services/{pdf_service,query_pipeline}.py`
- Test: `tests/test_hardening.py`

**Interfaces:**
- Produces: `pdf_service.data_only_fetcher(url: str)` (raises `ValueError` unless the URL starts with `data:`).

- [ ] **Step 1: Write the failing tests**

```python
def test_sql_is_not_logged():
    assert engine.echo is False and engine.sync_engine.hide_parameters is True

async def test_unknown_origin_gets_no_cors_header(client):
    r = await client.get("/health", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in r.headers

def test_export_cannot_read_files():
    with pytest.raises(ValueError):
        data_only_fetcher("file:///etc/passwd")

async def test_export_escapes_user_text(...):
    # case name '<link rel=attachment href="file:///x">', weasyprint faked to capture the HTML
    assert "<link rel=attachment" not in captured_html

async def test_export_without_weasyprint_is_an_error(...):
    assert r.status_code == 503   # and nothing was stored
```

- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement.** `create_async_engine(echo=False, hide_parameters=True)`. CORS takes the configured list, `allow_credentials=False`. Jinja `autoescape=True`; pass `url_fetcher` to WeasyPrint (use the installed version's fetcher API); delete the fake-PDF fallback. In `query_pipeline`, the parse-failure log records only the response length.
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Commit** `fix: stop logging patient data and lock down PDF export`

---

### Task 6: Redaction

**Files:**
- Create: `app/services/redaction.py`
- Test: `tests/test_redaction.py`

**Interfaces:**
- Produces:
  - `redact(texts: Sequence[str], names: Sequence[str] = ()) -> tuple[list[str], dict[str, str]]` (mapping is placeholder to original, shared across texts)
  - `restore(text: str, mapping: dict[str, str]) -> str`
  - `async restore_stream(chunks: AsyncIterator[str], mapping) -> AsyncIterator[str]`
- Placeholders: `<PHONE_1>`, `<EMAIL_1>`, `<ID_1>`, `<NAME_1>`.

- [ ] **Step 1: Write the failing tests**

```python
@pytest.mark.parametrize("secret", [
    "9876543210", "98765 43210", "+91-9876543210", "९८७६५४३२१०",
    "ramesh@example.com", "1234 5678 9012",
])
def test_redacts(secret):
    (out,), mapping = redact([f"contact {secret} today"])
    assert secret not in out and restore(out, mapping) == f"contact {secret} today"

@pytest.mark.parametrize("secret,text", [
    ("P/123456/01/2026", "Policy number P/123456/01/2026"),
    ("MH88231", "claim no: MH88231"),
    ("Sunita Patil", "Smt. Sunita Patil was admitted"),
])
def test_redacts_labelled_ids_and_titled_names(secret, text): ...

def test_known_names_any_case():
    (out,), _ = redact(["ASHA rao and Asha Rao"], names=["Asha Rao"])
    assert "rao" not in out.lower()

@pytest.mark.parametrize("keep", ["17-12-2026", "₹1,50,000", "Rs 100000", "rule 11-M", "within 24 hours", "call 112"])
def test_keeps(keep):
    assert redact([keep])[0] == [keep]

async def test_restore_stream_split_placeholder():
    mapping = {"<PHONE_1>": "9876543210"}
    # chunks ["call <PHO", "NE_1", "> now"] -> joined output "call 9876543210 now"
```

- [ ] **Step 2: Run.** Expected: FAIL (module missing).
- [ ] **Step 3: Implement.** Regex only. Match digits on a copy where Devanagari digits are translated to ASCII (same length), then cut spans from the original. Policy and ID numbers are matched after `policy|claim|member|UHID|TPA` + `no|number|id`. `restore_stream` holds back a trailing unclosed `<`.
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Commit** `feat: redact personal details`

---

### Task 7: One Sarvam client for every chat call

**Files:**
- Rewrite: `app/services/llm_service.py`
- Modify: `app/config.py` (add `SARVAM_API_KEY`, `SARVAM_BASE_URL`, `SARVAM_MODEL="sarvam-105b"`; remove `NIM_MODEL` and `GROQ_*`), `app/services/retrieval/{router,crag}.py`, `app/services/ingestion/{metadata_extractor,graph_builder}.py`, `app/services/{query_pipeline,template_service,draft_service,suggestion_service}.py`, `seeds/seed_prompts.py`
- Test: `tests/test_llm.py`

**Interfaces:**
- Consumes: `redact`, `restore`, `restore_stream` (Task 6).
- Produces:
  - `class LLMUnavailable(Exception)`
  - `llm_service.complete(messages, system_prompt="", *, json_mode=False, max_tokens=2048, temperature=0.0, names=()) -> str`
  - `llm_service.complete_stream(messages, system_prompt, *, json_mode=True, names=()) -> AsyncIterator[str]`
  - `TemplateService.smooth(rendered_text, names=()) -> str`

- [ ] **Step 1: Write the failing tests**, faking `llm_service.client.chat.completions.create`:

```python
async def test_secrets_never_leave(fake_create):
    out = await llm_service.complete([{"role": "user", "content": "I am Asha Rao, 9876543210"}], names=["Asha Rao"])
    sent = json.dumps(fake_create.calls[0]["messages"])
    assert "Asha" not in sent and "9876543210" not in sent

async def test_reply_is_restored(fake_create): ...      # reply "<PHONE_1>" comes back as the number
async def test_empty_reply_raises(fake_create): ...     # content "" -> LLMUnavailable
async def test_error_raises(fake_create): ...           # create raises -> LLMUnavailable
async def test_small_max_tokens_is_raised(fake_create): # asked 200, sent >= 2048
    ...
async def test_smoothing_is_plain_text_and_falls_back(fake_create):
    # smooth() sends no response_format; on LLMUnavailable returns the input unchanged

@pytest.mark.parametrize("prompt,values", [
    (ROUTER_PROMPT, {"query": "q"}), (METADATA_PROMPT, {"chunk_text": "t"}),
    (GRAPH_EXTRACTION_PROMPT, {"chunk_text": "t"}),
    (SEED_PROMPT, {"state_code": "MH", "chunks": "[]", "wiki_entries": "[]", "query": "q"}),
])
def test_prompts_format(prompt, values):
    prompt.format(**values)

async def test_graph_stores_entities(db, fake_create): ...   # one entity in, one LegalEntity row out
```

- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement.** `AsyncOpenAI(base_url=SARVAM_BASE_URL, api_key=SARVAM_API_KEY)`. Always pass `reasoning_effort="low"` and at least `max_tokens=2048` (reasoning tokens count against it). Redact all message contents and the system prompt in one `redact` call. All other services call `llm_service` instead of building Groq clients.
  - Escape braces (`{{ }}`) in the three prompts and the seed prompt. Move the seed text to module constant `SEED_PROMPT`, and give the seeded row an `id` and `version_tag="v1"`.
  - Graph insert: `values(metadata=...)`, not `metadata_json`.
  - CRAG: redact the query before the Firecrawl web search.
  - `query_pipeline` passes the case owner's `full_name` as `names`, and on `LLMUnavailable` yields `{"error": "LLM services unavailable"}` with no detail.
  - `DraftService` passes the values of variables ending in `_name`; `SuggestionService` passes the owner's `full_name`.
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Commit** `feat: use Sarvam for all chat calls`

---

### Task 8: Search on Postgres only

**Files:**
- Create: `migrations/versions/0002_pgvector.py`
- Modify: `app/models/db/{chunk,llm_wiki_entry}.py`, `app/services/ingestion/{embedder,indexer,orchestrator}.py`, `app/services/retrieval/{coarse_retriever,triple_path,retrieval_service}.py`, `app/config.py` (add `SARVAM_EMBEDDING_MODEL="embeddinggemma-2"`, `CONTEXT_TOP_N=8`; remove `QDRANT_*`, `NIM_BASE_URL`, `NVIDIA_*`, `RERANK_TOP_N`)
- Delete: `app/services/retrieval/reranker.py`
- Test: `tests/test_search.py`, `tests/test_ingestion.py`

**Interfaces:**
- Consumes: `redact` (Task 6), `llm_service.complete` (Task 7).
- Produces:
  - `EMBEDDING_DIM = 768`, `class EmbeddingError(Exception)`
  - `embedder.embed_query(text: str) -> list[float]` (redacted, prefixed `task: search result | query: `)
  - `embedder.embed_documents(texts: list[str]) -> list[list[float]]` (prefixed `title: none | text: `)
  - `Chunk.embedding = Column(Vector(768), nullable=False)`; `qdrant_point_id` removed; wiki embedding `Vector(768)`

- [ ] **Step 1: Write the failing tests**

```python
async def test_search_finds_chunks_with_only_postgres(db, fake_models):
    # index an L2 section and two L3 children with fixed 768-d vectors, state "MH"
    result = await retrieval_service.retrieve_full("detained over unpaid bill", "MH", db)
    assert CHUNK_TEXT in [c.chunk_text for c in result.chunks]

async def test_central_law_found_for_state_query(db, fake_models):
    # the matching section and child have state_code "ALL"; an unrelated "MH" section also exists
    assert CENTRAL_TEXT in [c.chunk_text for c in result.chunks]

async def test_embedding_failure_raises(monkeypatch):
    with pytest.raises(EmbeddingError):
        await embedder.embed_documents(["x"])

async def test_wrong_vector_size_raises(monkeypatch): ...  # a 1024-d reply -> EmbeddingError
async def test_prefixes_and_redaction(fake_embeddings): ... # exact prefixes; no phone number in a query input

async def test_failed_ingestion_can_be_retried(db, tmp_path, monkeypatch):
    # parser and llm_service faked. First run: embedder raises -> job "failed", no chunks; second run on the same file -> "complete"
```

`fake_models` patches `embedder.embed_query` to a fixed vector and `llm_service.complete` to return router JSON or CRAG scores of 0.9. Also add `"qdrant_client" not in sys.modules` to the first test.

- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement.**
  - `0002_pgvector`: add `chunks.embedding vector(768)`, drop `qdrant_point_id`, drop and re-add `llm_wiki_entries.embedding` as `vector(768)`. The `chunks` table is empty, so no backfill.
  - Dense score is `1 - Chunk.embedding.cosine_distance(vec)`; the tag filter is `Chunk.topic_tags.overlap(tags)`; every state filter, coarse included, is `state_code IN (state, 'ALL')`.
  - Run the three retrieval paths **one after another**: one `AsyncSession` cannot run queries concurrently. Then take `merged[:CONTEXT_TOP_N]` (no reranker) and delete `_hydrate_chunk_text`.
  - Embedder raises after 3 attempts; batch 32.
  - Orchestrator: skip only if the same hash has a `complete` job (use `.first()`); on failure `await db.rollback()` before marking `failed`.
- [ ] **Step 4: Run** `pytest tests -v`. Expected: PASS, including `test_models_match_migrations`.
- [ ] **Step 5: Commit** `feat: move vector search to pgvector`

---

### Task 9: Remove the old services and prove it runs

**Files:**
- Create: `.dockerignore` (`venv`, `.env`, `__pycache__`, `tests`, `PLANS`, `REPORTS`), `scripts/smoke_sarvam.py`
- Modify: `app/services/{enforcement_service,template_service}.py`, `docker-compose.yml`, `requirements.txt`, `Dockerfile`, `.env.example`, `../README.md`

- [ ] **Step 1: Remove Redis, Qdrant and Groq.** Delete the Redis clients and cache block, the `redis` and `qdrant` compose services, and `redis`, `qdrant-client`, `groq` from requirements. `.env.example` lists exactly the fields left in `config.py`, with empty secrets.
- [ ] **Step 2: Dockerfile.** Before `pip install`: `apt-get install -y --no-install-recommends libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0 fonts-noto-core` (Noto covers Hindi). `.dockerignore` keeps `.env` out of the image.
- [ ] **Step 3: Check nothing is left.** `git grep -niE "qdrant|redis|groq|nvidia|clerk" -- app requirements.txt docker-compose.yml .env.example`. Expected: no output.
- [ ] **Step 4: Run from clean.** `pytest tests -v` all pass; `docker compose up -d postgres minio`; `alembic upgrade head`; run the four seed scripts; start `uvicorn app.main:app` and check `GET http://localhost:8000/health` returns `{"status":"ok"}`. Then `docker build -t arogyaone-api .` and `docker run --rm arogyaone-api python -c "import weasyprint"` exits 0. The compose `api` service reads `localhost` addresses from `.env`: give it `POSTGRES_HOST: postgres` and `MINIO_ENDPOINT: minio:9000` under `environment`.
- [ ] **Step 5: Live Sarvam check** (needs the user's key, training opt-out on). `scripts/smoke_sarvam.py` uses made-up text to make one plain call, one JSON call, one embedding call (length 768) and one call with a single tool, in English and Hindi, printing pass or fail for each. Record the results in the commit message: tool calling is what M3 depends on.
- [ ] **Step 6: Commit** `chore: remove Qdrant, Redis and Groq`

**M1 is done when** Task 3's and Task 8's tests pass with only Postgres and MinIO running.

---

## Needed from you

| Item | Needed by |
|---|---|
| Docker Desktop running | Task 1 |
| Supabase project (Mumbai) with asymmetric signing keys; its URL in `.env` | Live sign-in only; tests use their own key |
| Sarvam API key, training turned off | Task 9, step 5 |
| Your Supabase user ID in `ADMIN_USER_IDS` | First real ingestion (M2) |

## Left for later

- **M2:** ingestion ignores the `state_code` and `source_law` form values; the enforcement seed data cites wrong Acts; full-text search requires every word of a question to match.
- **M3:** guest `POST /agent` with a real rate limit, redaction consent in the app, Claude fallback, the PDF template's empty fields.
- **No milestone yet:** deploying to Cloud Run and Supabase, which a demo on a real phone needs.

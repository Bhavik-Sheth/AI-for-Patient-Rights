# ArogyaOne: AI for Patient Rights

ArogyaOne is an AI-powered legal assistant designed to empower patients by helping them understand their rights, navigate legal complexities, and draft official complaints or notices when facing medical grievances.

> **Direction:** the project is moving to a mobile app with an AI case agent. See [docs/CONTEXT.md](docs/CONTEXT.md) for the full picture and [docs/architecture.md](docs/architecture.md) for what to build first. The rest of this file describes the backend and the older web app.

## Features

- **AI-Powered Legal Assistant**: Chat with an intelligent agent capable of analyzing medical grievances and providing actionable legal advice.
- **RAG Pipeline**: Retrieves highly relevant context from legal databases (e.g., Clinical Establishments Act, Consumer Protection Act) to ground the AI's responses.
- **Document Generation**: Export consultations and draft official documents as PDFs using predefined templates.
- **Emergency Rights**: Quick access to essential patient rights in critical situations.
- **Case Dashboard**: Track active cases, their statuses, timelines, and chat history.

## Tech Stack

- **Mobile app**: Flutter, in `app/` (see `app/README.md`)
- **Legacy web app**: React, Vite, Tailwind CSS, in `frontend/` (not connected to this backend)
- **Backend**: FastAPI (Python)
- **Database**: PostgreSQL with pgvector (via Alembic & SQLAlchemy), plus MinIO for files
- **AI/LLM**: Integrated LLM RAG Pipeline

Picking up the work? Start with [docs/HANDOVER.md](docs/HANDOVER.md).

## Quickstart

Follow these steps to run the application locally.

### 1. Start the Backend

1. **Environment Setup:** Ensure you have Python 3.10+ installed.
2. **Install Dependencies:**
   ```bash
   cd backend
   python -m venv venv
   source venv/bin/activate  # On Windows use `venv\Scripts\activate`
   pip install -r requirements.txt
   ```
3. **Start the services** (needs Docker). First copy `.env.example` to `.env` if you don't have one, and fill it in; `POSTGRES_PASSWORD`, `MINIO_ACCESS_KEY` and `MINIO_SECRET_KEY` must be set. For sign-in and ingestion, also set:
   - `SUPABASE_URL` (required): your Supabase project's URL. Without it every signed-in request is refused. The project must use asymmetric JWT signing keys (ES256 or RS256); tokens signed with the legacy shared secret are rejected.
   - `ADMIN_USER_IDS`: comma-separated Supabase user ids that may ingest documents. If it is empty, nobody can.
   ```bash
   docker compose up -d postgres minio
   ```
   **If you have a database volume from an older version,** start with a fresh one: the migrations do not upgrade it. **Removing the old volume permanently deletes all data in it**, so back up anything you need first. Find its name with `docker volume ls` (usually `backend_postgres_data`), then:
   ```bash
   docker compose down
   docker volume rm backend_postgres_data
   docker compose up -d postgres minio
   ```
4. **Database migration and seed data:**
   ```bash
   alembic upgrade head
   python seeds/seed_prompts.py
   python seeds/seed_templates.py
   python seeds/seed_enforcement.py
   python seeds/seed_pdf_templates.py
   ```
5. **Run the API:**
   ```bash
   uvicorn app.main:app --reload
   ```
   The backend API will be available at `http://localhost:8000`.

6. **Official sources,** without which the agent confirms nothing: see [docs/HANDOVER.md](docs/HANDOVER.md#official-sources).

To try the app without a Sarvam key, run `python scripts/dev_scripted_agent.py` instead of steps 4 to 6.

### 2. The legacy web app (optional)

The React app in `frontend/` is legacy and is **not connected** to this backend: it signs in with Clerk, and the backend accepts only Supabase tokens, so its signed-in requests are refused. The Flutter app in `app/` replaces it. To look at the old screens:

1. **Install Dependencies:**
   ```bash
   cd frontend
   npm install
   ```
2. **Run Dev Server:**
   ```bash
   npm run dev
   ```
   The application will be available at `http://localhost:5173`.

## Architecture & Integration

- The Flutter app (once merged) signs in with Supabase and calls the FastAPI backend.
- Key modules in the backend (`app/services`) handle AI retrieval (RAG), PDF generation, storage, and suggestion parsing.

## License
MIT

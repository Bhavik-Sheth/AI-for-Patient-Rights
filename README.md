# ArogyaOne: AI for Patient Rights

ArogyaOne is an AI-powered legal assistant designed to empower patients by helping them understand their rights, navigate legal complexities, and draft official complaints or notices when facing medical grievances.

> **Direction:** the project is moving to a mobile app with an AI case agent. See [docs/CONTEXT.md](docs/CONTEXT.md) for the full picture and [docs/architecture.md](docs/architecture.md) for what to build first. The rest of this file describes the current web app.

## Features

- **AI-Powered Legal Assistant**: Chat with an intelligent agent capable of analyzing medical grievances and providing actionable legal advice.
- **RAG Pipeline**: Retrieves highly relevant context from legal databases (e.g., Clinical Establishments Act, Consumer Protection Act) to ground the AI's responses.
- **Document Generation**: Export consultations and draft official documents as PDFs using predefined templates.
- **Emergency Rights**: Quick access to essential patient rights in critical situations.
- **Case Dashboard**: Track active cases, their statuses, timelines, and chat history.

## Tech Stack

- **Frontend**: React, Vite, Tailwind CSS
- **Backend**: FastAPI (Python)
- **Database**: PostgreSQL with pgvector (via Alembic & SQLAlchemy), plus MinIO for files
- **AI/LLM**: Integrated LLM RAG Pipeline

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
3. **Start the services** (needs Docker). First copy `.env.example` to `.env` if you don't have one, and fill it in; `POSTGRES_PASSWORD`, `MINIO_ACCESS_KEY` and `MINIO_SECRET_KEY` must be set.
   ```bash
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

### 2. Start the Frontend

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

The frontend and backend are fully integrated. 
- The React application communicates with the FastAPI backend to persist chats, create new cases, retrieve documents, and stream LLM outputs.
- Key modules in the backend (`app/services`) handle AI retrieval (RAG), PDF generation, storage, and suggestion parsing.

## License
MIT

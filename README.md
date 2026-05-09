# NyayaSwasth: AI for Patient Rights

NyayaSwasth is an AI-powered legal assistant designed to empower patients by helping them understand their rights, navigate legal complexities, and draft official complaints or notices when facing medical grievances.

## Features

- **AI-Powered Legal Assistant**: Chat with an intelligent agent capable of analyzing medical grievances and providing actionable legal advice.
- **RAG Pipeline**: Retrieves highly relevant context from legal databases (e.g., Clinical Establishments Act, Consumer Protection Act) to ground the AI's responses.
- **Document Generation**: Export consultations and draft official documents as PDFs using predefined templates.
- **Emergency Rights**: Quick access to essential patient rights in critical situations.
- **Case Dashboard**: Track active cases, their statuses, timelines, and chat history.

## Tech Stack

- **Frontend**: React, Vite, Tailwind CSS
- **Backend**: FastAPI (Python)
- **Database**: SQLite (via Alembic & SQLAlchemy)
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
3. **Database Migration (Optional but recommended):**
   ```bash
   alembic upgrade head
   ```
4. **Run the API:**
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

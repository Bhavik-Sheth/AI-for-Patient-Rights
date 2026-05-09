# NyayaSwasth Integration Instructions

The frontend and backend are now integrated. Follow these steps to run the application.

## 1. Start the Backend

1.  **Environment Setup:** Ensure you have Python 3.10+ installed.
2.  **Install Dependencies:**
    ```bash
    cd backend
    pip install -r requirements.txt
    ```
3.  **Database Migration (Optional but recommended):**
    ```bash
    alembic upgrade head
    ```
4.  **Run with Uvicorn:**
    ```bash
    uvicorn app.main:app --reload
    ```
    The API will be available at `http://localhost:8000`.

## 2. Start the Frontend

1.  **Install Dependencies:**
    ```bash
    cd frontend
    npm install
    ```
2.  **Run Dev Server:**
    ```bash
    npm run dev
    ```
    The app will be available at `http://localhost:5173`.

## 3. Verify Integration

1.  Open `http://localhost:5173` in your browser.
2.  Type a legal grievance in the main text area (e.g., "I was overcharged for a blood test") and click **Analyze**.
3.  You should be redirected to a new case dashboard, and the AI should begin streaming a response.
4.  Navigate to **My Active Cases** in the top bar to see the list of cases fetched from the backend.
5.  All data (chat history, case status, timeline) is now persistent and served by the FastAPI backend.

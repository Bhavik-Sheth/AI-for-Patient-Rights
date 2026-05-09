# Frontend Context: NyayaSwasth Legal Assistant

This document outlines the current state, functionality, and future requirements of the NyayaSwasth frontend application.

## 1. Endpoints Needed (Mocked/Expected)

Based on the current frontend implementation, the following API endpoints are expected from the backend:

- **`POST /query`** (Body: `{ new_case: true }`): Creates a new blank case session and returns a new `case_id`.
- **`POST /api/v1/query`** (Body: `{ query: "...", state_code: "MH" }`): Submits a user's initial legal query with their jurisdiction context to create a new case analysis and returns a `query_id` or `case_id`.
- **`POST /api/v1/query`** (with `session_id` or `case_id`): Submits follow-up chat messages to the Case Assistant within an ongoing case.
- **`POST /api/v1/enforce`** (Body: `{ grievance_type: 'Medical Negligence', state_code: 'MH' }`): Triggered when a user clicks "Acknowledge & Proceed" on suggested actions. Advances the legal procedure/enforcement timeline.

*(Additional endpoints will be needed for fetching active cases, retrieving document templates, uploading files, generating PDFs, and user authentication.)*

## 2. UI Aspects & Design System

The application utilizes a **Neumorphic (Soft UI)** design language, characterized by subtle inset and outset shadows (e.g., `shadow-[16px_16px_32px_#E3DED1,-16px_-16px_32px_#FFFFFF]`) to create a tactile, premium feel.

**Key UI Components:**
- **Navigation (Layout.jsx):** A persistent top bar with links to Home, My Cases, Document Templates, a Notification dropdown, Profile, and a Help/Tour button.
- **Home Page (Home.jsx):** 
  - Jurisdiction selector (State chip).
  - Main input area supporting text and voice (Web Speech API).
  - Quick action buttons (Emergency Rights, Document Templates).
  - Recent Insights timeline.
- **My Cases (LiveCases.jsx):** Bento-style grid cards showing case status, category, jurisdiction, last active time, and calls-to-action.
- **Case Dashboard (CaseDashboard.jsx):** A split-pane view.
  - **Left Column:** Case overview, AI Case Assistant chat interface, Suggested Course of Action (with inline editing), and "Rights Invoked" chips.
  - **Right Column:** Sticky "Enforcement Tracker" timeline showing the progression of the case (Case Filed -> Initial Review -> Evidence Gathering -> Mediation).
- **Document Templates (DocumentTemplates.jsx):** Filterable grid of pre-drafted legal formats (e.g., Hospital Grievance, Consumer Forum Petition, RTI Application).
- **Modals:**
  - **Emergency Rights Modal:** Quick-reference cards for immediate protections (Right to Safe Care, Information, etc.) with legal sources.
  - **File Attachment Modal:** Drag-and-drop zone for evidence (PDF, JPG, DOCX) with file listing and optional notes.
  - **PDF Export Modal:** Configuration checklist (Query Thread, Timeline, Drafts, Legal Basis, etc.) with a live, visual 1:1 preview of the generated document.
  - **Legal Source Modal:** Displays full legal text and citations when a "Right Invoked" chip is clicked.
  - **State Selection Modal:** For setting user jurisdiction.
- **Guided Tour:** Uses `intro.js-react` to provide a walkthrough for first-time users.

## 3. UX and User Flow

1. **Onboarding:** First-time visitors are greeted with an interactive tour explaining the main sections.
2. **Context Setting:** The user selects their state (e.g., Maharashtra) to ensure jurisdictionally accurate advice.
3. **Query Submission:** The user describes their grievance using the large text area or via voice dictation. They can attach initial evidence here.
4. **Case Investigation:** Navigating to the `CaseDashboard`, the user interacts with the AI Assistant to provide more details. The AI dynamically updates a "Suggested Course of Action".
5. **Action & Enforcement:** The user reviews the suggestions, makes any manual edits, and clicks "Acknowledge & Proceed". This advances the Enforcement Tracker (e.g., from "Initial Review" to "Evidence Gathering").
6. **Documentation & Export:** The user can view the specific "Rights Invoked" and read the actual law. Once ready, they can export the entire interaction, including drafted complaint letters, into a clean PDF to send to authorities.
7. **Alternative Routes:** Users facing immediate crises can access "Emergency Rights" from the Home page. Users who just want a template can bypass the AI analysis and download standard forms from the "Document Templates" page.

## 4. Pending Requirements & Next Steps

To make this frontend fully production-ready, the following aspects need to be implemented:

- **Backend Integration:** Replace the mocked `console.log` and `setTimeout` calls with actual API hooks (e.g., Axios or RTK Query).
- **Global State Management:** Implement Context API, Redux, or Zustand to manage global state such as User Context, Jurisdiction (State Code), and Active Case data to prevent prop-drilling and ensure consistency across routes.
- **Robust Voice Handling:** Improve the `Web Speech API` implementation in `Home.jsx` to better handle interim vs. final transcripts and manage browser compatibility/fallback.
- **Actual PDF Generation:** Implement a library like `jspdf` and `html2canvas` (or `react-pdf`) to generate the actual PDF file from the configuration selected in `PDFExportModal.jsx`.
- **File Upload Logistics:** Implement multipart/form-data uploading in the `FileAttachmentModal`, including progress bars and error handling.
- **Edit Suggestions Feature:** Implement the "Edit All Suggestions" functionality in the Case Dashboard (currently triggers a "Not implemented yet" alert).
- **Authentication:** Add login/signup flows and secure routing.
- **Real-time Notifications:** Replace the static notification dropdown in `Layout.jsx` with a WebSocket or polling-based system.

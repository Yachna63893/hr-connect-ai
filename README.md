# HR Connect AI

Full-stack, responsive HR SaaS application for employee relationship management, AI-assisted meeting documentation, follow-up tracking, and PDF/Word document automation.

## Stack

- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS, Framer Motion, Recharts, Lucide Icons
- **Backend:** FastAPI, SQLAlchemy 2, Pydantic v2, ReportLab (PDF), python-docx (Word), Google Gemini API (`google-genai`)
- **Database:** **PostgreSQL** in production deployment (`DATABASE_URL`), zero-setup **SQLite** locally (`backend/data/hr_connect.db`)
- **AI Processing:** Server-side Gemini API with an intelligent **offline rules fallback** (no API key needed for local demos)

---

## Key Features

- **Light & Dark Theme** with a sleek navy sidebar, violet accents, initials avatars, status badges, and subtle Framer Motion transitions.
- **Session Auth:** Login, logout, protected API routes, PBKDF2-SHA256 hashed passwords, HMAC-signed bearer tokens, and demo credentials quick-fill.
- **Dashboard:** KPI cards, overdue alert banner, interactive Recharts visualizations (trend area chart, task donut, department bars, category bars), upcoming deadlines quick-complete, and activity feed.
- **Employee CRM:** Searchable/filterable directory, add/edit/delete modals, validation, and employee-wise profile history (meetings, tasks, documents with PDF/DOCX downloads).
- **AI Meeting Assistant:**
  - Includes a **One-Click WFH Demo** using: *"Rahul requested work from home. Manager approval is required. HR must send confirmation by Friday."*
  - Extracts **two tasks** and assigns **Friday ONLY to the confirmation task** (manager approval has no deadline unless stated!).
  - Editable title, category, sentiment, executive summary, key points, owners, deadlines, and priorities before approval.
  - **Atomic approval** saves the meeting minutes, follow-up tasks, and document record together in a single transaction.
- **Document Automation:** Generate **Meeting Minutes** and **HR Interaction Reports**, live paper-style preview, working **PDF** and **Word (.docx)** downloads, searchable library, and delete.
- **Follow-up Tracker:** Filter tabs (All, Overdue, Pending, In Progress, Completed), inline owner/deadline/status updates, quick-add task modal, and complete/reopen toggles.
- **Monthly Briefings (Exception-Based Stakeholder Automation):**
  - 8-tab workspace: **Overview**, **Stakeholders**, **Collect Updates**, **AI Insights**, **Dependencies**, **Meeting Agenda**, **Reports & PPT**, and **Action Tracker**.
  - **Exception-Based Classification (USP):** Automatically classifies departments as **GREEN** (`>= 90%`, summary only), **YELLOW** (`70%–89%`), or **RED** (`< 70%` or critical blocker), with configurable thresholds and manual HR overrides.
  - **Token-Scoped Stakeholder Portal:** Unique `?briefing_token=<token>` links for saving drafts and submitting monthly updates.
  - **AI Consolidation & Agenda Generator:** Separates submitted facts from AI advisory recommendations; prioritizes Critical/At-Risk departments in the meeting agenda.
  - **Exports:** 10-slide PowerPoint (`.pptx` via `python-pptx`), PDF, Word (`.docx`), and Calendar (`.ics`) invitations.
  - **Demo Data:** One-click **Load Demo Data** button for 7 departments across 3 consecutive months.

---

## Demo Login Credentials

- **Email:** `hr@hrconnect.ai`
- **Password:** `HRConnect@2026`

*(Fictional employee seed data is created automatically on first launch.)*

---

## Zero-Setup Local Demo (Windows)

Double-click **`start.bat`** — it verifies dependencies, uses the prebuilt `frontend/dist`, starts FastAPI on `http://localhost:8000` (with zero-setup SQLite), and opens your browser automatically.

### Manual Local Development

**Backend:**
```bash
cd backend
pip install -r requirements.txt
# Optional: copy .env.example to .env and set GEMINI_API_KEY
python -m uvicorn app.main:app --reload --port 8000
```

**Frontend:**
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173` (Vite proxies `/api` to `http://localhost:8000`).

---

## Running Automated Tests

```bash
cd backend
python -m pytest -v
```

---

## Exact Cloud Deployment Steps (Vercel + Render + PostgreSQL)

### 1. Push Code to GitHub
```bash
git init
git add .
git commit -m "Build HR Connect AI (React + FastAPI + PostgreSQL)"
git branch -M main
git remote add origin https://github.com/<your-username>/hr-connect-ai.git
git push -u origin main
```

### 2. Deploy Backend & PostgreSQL on Render
1. Go to [https://dashboard.render.com](https://dashboard.render.com) and click **New + → Blueprint**.
2. Select your GitHub repo (`hr-connect-ai`). Render reads `render.yaml` automatically to provision:
   - **`hr-connect-ai-db`** (Managed PostgreSQL database)
   - **`hr-connect-ai-api`** (FastAPI Web Service using `rootDir: backend`)
3. Set environment variables on **`hr-connect-ai-api`**:
   - `CORS_ORIGINS` = `https://<your-vercel-app>.vercel.app` (you can update this after step 3)
   - `GEMINI_API_KEY` = *(optional)* your Google AI Studio Gemini API key
   - `GEMINI_MODEL` = `gemini-2.0-flash`
   - `DATABASE_URL` and `SECRET_KEY` are auto-wired by `render.yaml`.
4. Wait for the deploy to finish and verify `https://<your-render-service>.onrender.com/api/health` returns `{"status":"ok","database":"postgresql"}`.

### 3. Deploy Frontend on Vercel
1. Go to [https://vercel.com/new](https://vercel.com/new) and import the same GitHub repository.
2. Configure the project:
   - **Root Directory:** `frontend`
   - **Framework Preset:** `Vite`
   - **Build Command:** `npm run build`
   - **Output Directory:** `dist`
3. Add **Environment Variable**:
   - `VITE_API_URL` = `https://<your-render-service>.onrender.com` *(no trailing slash)*
4. Click **Deploy**.
5. Copy your live Vercel URL (`https://<your-vercel-app>.vercel.app`), return to Render → **`hr-connect-ai-api` → Environment**, set `CORS_ORIGINS` to that exact Vercel URL, and save (Render auto-restarts).

---

## Security Notes

- `GEMINI_API_KEY`, `SECRET_KEY`, and `DATABASE_URL` stay strictly server-side inside Render/backend environment variables and are never sent to the browser.
- `.env` files and local SQLite `.db` files are ignored by `.gitignore`.
- Seed records are fictional demonstration data only.

# ApplyFlow — Job Application Tracker Portal

A full-stack job-search workspace built with **Next.js + TypeScript** and **FastAPI + SQLAlchemy**. Track applications, hiring stages, follow-up tasks, recruiter contacts, documents, analytics and resume/JD keyword overlap.

## Features

- Email/password registration and login with JWT authentication
- User-scoped job application CRUD and search
- Hiring pipeline: Applied → OA → Interview → Offer / Rejected
- Stage-change history stored by the backend
- Tasks and reminders, with completion toggles
- Recruiter/contact records per application
- PDF, DOCX, DOC and TXT document upload (8 MB limit)
- Resume text extraction from PDF/DOCX/TXT
- Job-description keyword extraction and resume keyword overlap analysis
- Analytics: stage funnel, response rate and offer rate
- Swagger API docs at `http://localhost:8000/docs`

> The keyword match is a transparent keyword-overlap helper, not an ATS score or a guarantee of interview selection. Only include skills you genuinely possess.

## Requirements

- Python 3.10+
- Node.js 20+
- npm

## Run on Windows (PowerShell)

### 1. Start the backend

```powershell
cd backend
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn app.main:app --reload
```

Backend: `http://localhost:8000`  
API docs: `http://localhost:8000/docs`

The database `job_tracker.db` is created automatically in the backend folder. Uploaded documents are stored in `backend/uploads/`.

### 2. Start the frontend (new terminal)

```powershell
cd frontend
Copy-Item .env.example .env.local
npm install
npm run dev
```

Frontend: `http://localhost:3000`

Register an account from the sign-in page. Then add applications, tasks, contacts and documents.

## Run on macOS / Linux

Backend:

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload
```

Frontend, in another terminal:

```bash
cd frontend
cp .env.example .env.local
npm install
npm run dev
```

## Run tests

From `backend/`, with the virtual environment activated:

```bash
pytest -q
```

Frontend production build:

```bash
cd frontend
npm run build
```

## API overview

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/auth/register` | Create account |
| POST | `/api/auth/login` | Login |
| GET | `/api/auth/me` | Current user |
| GET/POST | `/api/applications` | List/create applications |
| GET/PUT/DELETE | `/api/applications/{id}` | Read/update/delete application |
| GET/POST | `/api/tasks` | List/create tasks |
| PATCH | `/api/tasks/{id}/complete` | Toggle task completion |
| GET/POST | `/api/applications/{id}/contacts` | List/add contacts |
| POST | `/api/applications/{id}/documents` | Upload an application document |
| GET | `/api/analytics` | Dashboard metrics |
| POST | `/api/keywords/analyze` | Compare JD and resume text |
| POST | `/api/keywords/extract-resume` | Extract text from uploaded resume |
| GET | `/api/reminders` | Pending tasks due within seven days |

All `/api` routes except register/login require `Authorization: Bearer <token>`.

## Configuration and deployment notes

- Backend defaults to SQLite for a zero-configuration local setup. To use PostgreSQL, set `DATABASE_URL` to a SQLAlchemy PostgreSQL URL and install a compatible PostgreSQL driver (for example `psycopg[binary]`).
- Set a strong random `SECRET_KEY` and configure `CORS_ORIGINS` before deployment.
- Set `NEXT_PUBLIC_API_URL` to the deployed backend URL before building the frontend.
- Local uploads and SQLite are suitable for development/demo use. For production, use managed PostgreSQL and private object storage, add HTTPS, rate limiting, account recovery, and background email delivery.
- Reminders currently appear in the dashboard/API and are not automatically emailed; connect an email provider and scheduler for production notifications.

## Project structure

```text
job-application-tracker/
├── backend/
│   ├── app/                 # FastAPI app, models, schemas, security, database
│   ├── tests/               # API integration tests
│   ├── uploads/             # Local uploaded documents
│   └── requirements.txt
├── frontend/
│   ├── app/                 # Next.js app and dashboard UI
│   ├── lib/api.ts           # Axios client and auth session helpers
│   └── package.json
├── README.md
└── .gitignore
```

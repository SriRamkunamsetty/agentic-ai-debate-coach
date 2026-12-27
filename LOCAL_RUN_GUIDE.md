# LOGOS.AI Local Run Guide

This guide runs the integrated project locally without requiring PostgreSQL, MongoDB, or AI-provider credentials. Development defaults use SQLite and deterministic heuristic analysis. External providers are optional.

## 1. Prerequisites

Install Git, Python 3.10 or newer, Node.js 18 or newer, and npm. Uncompressed 16-bit PCM WAV uploads work without FFmpeg via the built-in stdlib WAV fallback; install FFmpeg and FFprobe if you need compressed audio formats (MP3/M4A/OGG/WebM) during a direct host run. Docker Desktop is optional.

Check versions:

```bash
git --version
python --version
node --version
npm --version
ffmpeg -version
ffprobe -version
```

## 2. Clone the repository

```bash
git clone https://github.com/SriRamkunamsetty/agentic-ai-debate-coach.git
cd agentic-ai-debate-coach
```

Verify the latest local commit:

```bash
git log -3 --oneline --decorate
```

## 3. Start the backend directly

From the repository root, create and activate a virtual environment:

macOS/Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r backend/requirements.txt
cp backend/.env.example backend/.env
python -m uvicorn main:app --app-dir backend --reload --host 127.0.0.1 --port 8000
```

Windows PowerShell:

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r backend\requirements.txt
Copy-Item backend\.env.example backend\.env
python -m uvicorn main:app --app-dir backend --reload --host 127.0.0.1 --port 8000
```

The API should respond at `http://localhost:8000/health`, and interactive API documentation is at `http://localhost:8000/docs`. The default configuration uses `AI_PROVIDER=auto` (automatically falling back to deterministic local heuristics when no API keys are configured), SQLite fallback storage, disabled automatic transcription, and a local upload directory.

## 4. Start the frontend

Open a second terminal at the repository root:

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:3000`. The frontend uses `NEXT_PUBLIC_API_BASE_URL` (set to `http://localhost:8000/api/v1` in `frontend/.env.local`). Copy `frontend/.env.local.example` to `frontend/.env.local` to configure local API & Firebase settings.

## 5. Run the standalone AI/ML agents offline

Open a third terminal at the repository root:

macOS/Linux:

```bash
cd ai-ml
python -m pip install -r requirements.txt
AI_ML_MODE=local python -m app.run_flow "Either we ban all cars immediately, or the planet is doomed."
AI_ML_MODE=local python -m pytest -q tests/test_offline.py
```

Windows PowerShell:

```powershell
cd ai-ml
python -m pip install -r requirements.txt
$env:AI_ML_MODE="local"
python -m app.run_flow "Either we ban all cars immediately, or the planet is doomed."
python -m pytest -q tests/test_offline.py
```

`AI_ML_MODE=local` never calls an external provider. `AI_ML_MODE=auto` uses Groq/Gemini when keys are available and falls back locally. `AI_ML_MODE=provider` requires provider credentials.

## 6. Test the project

From the repository root:

```bash
python -m py_compile backend/*.py backend/routers/*.py backend/services/*.py ai-ml/app/*.py ai-ml/app/agents/*.py
PYTHONPATH=backend python -m pytest -q backend/test_ai_backend.py backend/tests/test_firebase_auth.py backend/tests/test_dashboards_and_reports.py ai-ml/tests/test_offline.py
python backend/tests/test_arena_engines.py
cd frontend
npm run build
```

With the backend already running, execute the real HTTP smoke tests from another terminal:

macOS/Linux:

```bash
cd backend
BASE_URL=http://127.0.0.1:8000 RUN_LIVE_API_TESTS=1 python -m unittest test_api -v
```

Windows PowerShell:

```powershell
cd backend
$env:BASE_URL="http://127.0.0.1:8000"
$env:RUN_LIVE_API_TESTS="1"
python -m unittest test_api -v
```

## 7. Use the main workflow

Register an account at `/signup`, sign in at `/login`, create a debate session from `/dashboard` or `/simulation`, submit arguments for analysis, review fallacies and counterarguments, complete presentation analysis, inspect coaching recommendations, and download reports from `/reports`. The reports page also supports certificate issuance for a completed session scoring at least 80 and public certificate verification.

## 8. Optional Firebase & LLM provider configuration

### Firebase Authentication & Cloud Firestore
The platform supports **Google Sign-In**, **Email/Password Auth**, and real-time **Cloud Firestore** sync (`users/{uid}/sessions`, `turns`, `drills`, `ballots`).
1. Copy `frontend/.env.local.example` to `frontend/.env.local` and fill in your Firebase Web App config (`NEXT_PUBLIC_FIREBASE_*`).
2. Set `FIREBASE_PROJECT_ID` in `backend/.env` (no service-account JSON required — RS256 ID tokens are verified via Google's public SecureToken X.509 certificates).
3. Deploy Auth providers and Firestore security rules via `npx -y firebase-tools@latest deploy --only auth,firestore`.
4. When Firebase keys are absent locally, `AuthCard` automatically falls back to direct local backend JWT login/registration (`/api/v1/auth/login` & `/api/v1/auth/register`).

### Real-Time Multi-Provider LLM Gateway (`AI_PROVIDER=auto`)
The backend defaults to `AI_PROVIDER=auto` and cascades across any configured provider in `backend/.env`:
- **OpenAI / OpenAI-compatible:** `OPENAI_API_KEY`, optional `OPENAI_API_BASE`, `AI_MODEL` (default `gpt-4o-mini`)
- **Groq Cloud:** `GROQ_API_KEY`, `GROQ_MODEL` (default `llama-3.1-8b-instant`)
- **Google Gemini:** `GEMINI_API_KEY`, `GEMINI_MODEL` (default `gemini-2.0-flash`)

If no keys are configured (or all providers fail), engines cleanly fall back to deterministic local heuristics and report `analysis_mode: "heuristic-fallback"`. Never commit `.env` or `.env.local` files.

For optional uploaded-audio transcription, set `TRANSCRIPTION_PROVIDER` and `TRANSCRIPTION_MODEL` in `backend/.env`. Uncompressed 16-bit PCM WAV uploads also work without FFmpeg via a built-in stdlib WAV fallback.

## 9. Docker alternative

With Docker Desktop installed and running:

```bash
docker compose up --build
```

The backend is exposed on port 8000 and the frontend on port 3000. Compose persists development data under `data/backend`, waits for the backend health check before starting the frontend, and installs FFmpeg inside the backend image.

## 10. Common problems

If the backend reports that port 8000 is already in use, stop the old process or use another port and update `NEXT_PUBLIC_API_BASE_URL`. If the frontend cannot reach the backend, confirm that the backend is running and that `NEXT_PUBLIC_API_BASE_URL` ends with `/api/v1`. If a compressed audio upload fails during a direct host run, install FFmpeg and FFprobe, upload a 16-bit PCM WAV file, or run the backend through Docker. If a PostgreSQL or MongoDB connection warning appears during development, leave the SQLite fallback enabled unless those services are intentionally configured.

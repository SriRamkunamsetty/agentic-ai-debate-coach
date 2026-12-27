# 🎯 LOGOS.AI: Agentic AI Debate Coach & Presentation Analytics Platform

[![FastAPI](https://img.shields.io/badge/FastAPI-0.111%2B-009688.svg?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![Next.js](https://img.shields.io/badge/Next.js-14.2-black.svg?logo=next.js&logoColor=white)](https://nextjs.org)
[![Firebase](https://img.shields.io/badge/Firebase-Auth%20%26%20Firestore-FFCA28.svg?logo=firebase&logoColor=black)](https://firebase.google.com)
[![Python](https://img.shields.io/badge/Python-3.10%2B-blue.svg?logo=python&logoColor=white)](https://www.python.org)
[![React](https://img.shields.io/badge/React-18-61DAFB.svg?logo=react&logoColor=black)](https://react.dev)
[![Kubernetes](https://img.shields.io/badge/Kubernetes-Production-326CE5.svg?logo=kubernetes&logoColor=white)](k8s/)
[![Celery](https://img.shields.io/badge/Celery-Distributed-37814A.svg?logo=celery&logoColor=white)](backend/celery_app.py)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

---

## 📑 Table of Contents
- [📖 About](#-about)
- [🏗️ System Architecture](#️-system-architecture)
- [🌟 Core Architectural Features](#-core-architectural-features)
- [🔌 Key API Endpoints](#-key-api-endpoints)
- [🛠️ Technology Stack](#️-technology-stack)
- [🚀 Quick Start (Docker & Local Dev)](#-quick-start-running-locally)
- [☸️ Kubernetes Production Deployment](#️-kubernetes-production-deployment)
- [🔄 CI/CD Pipeline & Security](#-cicd-pipeline--security)
- [📸 Platform UI & Output Screenshots](#-platform-ui--output-screenshots)
- [📁 Repository Structure](#-repository-structure)
- [🧪 Testing & Validation](#-testing--validation)

---

## 📖 About

**LOGOS.AI** is an enterprise, production-grade **Agentic AI Debate Coach & Presentation Analytics Platform**. Engineered for learners, competitive debaters, coaches, educators, and executive speakers, it elevates public speaking and formal argumentation from subjective intuition into a rigorously measured engineering discipline.

### Live Cloud Deployments (Vercel)
| Service | Live URL | Vercel Root Directory |
|---|---|---|
| 🌐 **Web Application UI (Next.js 14)** | **[https://logos-ai-tau.vercel.app](https://logos-ai-tau.vercel.app)** | `frontend` |
| ⚡ **Backend API Gateway (FastAPI)** | **[https://logos-ai-api.vercel.app](https://logos-ai-api.vercel.app)** | `backend` |
| 📚 **Interactive Swagger API Docs** | **[https://logos-ai-api.vercel.app/docs](https://logos-ai-api.vercel.app/docs)** | `backend` |

> **Deploying this monorepo on Vercel?** Create two linked Vercel projects (or configure Vercel Services Beta): set Project 1's Root Directory to `frontend` (with `NEXT_PUBLIC_API_BASE_URL=https://<your-api-url>/api/v1`) and Project 2's Root Directory to `backend`. Opening the API URL in a browser renders the interactive **API Gateway Portal** linking directly to `/docs` and the web application.

### Why LOGOS.AI?
* **Firebase Auth + Cloud Firestore**: Production **Google Sign-In** & **Email/Password** authentication (with backend RS256 ID token verification via `POST /api/v1/auth/firebase`, rotating refresh tokens, and automatic local JWT fallback when Firebase keys are absent) paired with owner-isolated **Cloud Firestore** sync (`firestore.rules` + `firestore.indexes.json`).
* **Real-Time Multi-Provider LLM Gateway (`AI_PROVIDER=auto`)**: Unified failover cascade across **OpenAI / OpenAI-compatible → Groq → Google Gemini → Deterministic Heuristic Fallback** with explicit `analysis_mode` transparency across Argument Analysis, Simulation, Toulmin Parsing, Fact Checking, and the 3-Judge Panel.
* **Toulmin Analytical Deconstruction**: Decomposes raw arguments into **Claim, Grounds, Warrant, Backing, Qualifier, and Rebuttal** with a real **directed SVG dependency graph** and accurate pre-placeholder completeness scoring.
* **3-Judge WSDC / BP Championship Swarm**: Simulates a symmetric, unbiased tournament adjudication panel (**Judge Matter**, **Judge Manner**, **Judge Method**) awarding speaker scores on the 65–88 tournament scale.
* **Empirical Claim Audit & 19-Fallacy Taxonomy**: Extracts statistical/cited assertions for attribution & plausibility auditing while classifying arguments across a canonical **19-fallacy taxonomy** (*Post Hoc, Tu Quoque, Texas Sharpshooter, Equivocation, Fallacy Fallacy*, etc.).
* **iOS 26 Fluid Liquid Glass UI & Micro-Animations**: Floating frosted pill navbar with spring-sliding active thumb, live animated hero terminal cycling 3 debate scenarios, organic audio waveforms, scroll-reveal choreography, and full `prefers-reduced-motion` support.
* **Multi-Page ReportLab PDFs & 4-Sheet Excel Exports**: Publication-grade styled PDFs with horizontal score bars and `Page X of Y` footers, 4-sheet `.xlsx` workbooks, real DB certificate tracking, and async Celery task endpoints with safe inline fallback.
* **End-to-End Dashboards (4 Roles)**: Real telemetry for **Learner** (live weekly deltas, score trend chart, `most_frequent_fallacy` vs `top_fallacy_avoided`), **Coach** (scoped to active `CoachAssignment` cohorts with inline assign & feedback UI), **Educator** (rankings, levels, topic breakdown), and **Admin** (live avg/p95 latency, availability uptime, 7-agent fleet status, audit stream).
* **Enterprise DevOps & Cloud Scale**: Multi-stage non-root Docker images with build-time `NEXT_PUBLIC_*` args, Kubernetes HPA/PVC/RollingUpdate manifests with internal-only `/metrics`, multi-arch GHCR builds (`linux/amd64,linux/arm64`), and blocking Trivy `CRITICAL` scans.

---

## 🏗️ System Architecture

```mermaid
flowchart TB
    subgraph Client ["Next.js 14 App Router UI"]
        UI_Arena["/arena — Toulmin & 3-Judge Panel"]
        UI_Drills["/drills — Blitz, Speed Run & Metronome"]
        UI_Sim["/simulation — AI Personas & TTS"]
        UI_Pres["/presentation — Vocal Telemetry"]
    end

    subgraph API ["FastAPI Control Plane (Python 3.11+)"]
        R_Arena["/api/v1/arena/*"]
        R_Sim["/api/v1/simulation/* & WS"]
        R_Pres["/api/v1/presentation-analysis/*"]
        Metrics["/metrics (Prometheus)"]
    end

    subgraph AuthCloud ["Firebase (agentic-ai-debate-coach)"]
        FB_Auth["Firebase Auth\n(Google + Email/Password)"]
        FS[("Cloud Firestore (default)\nOwner-Isolated firestore.rules")]
    end

    subgraph Agents ["AI / ML & Swarm Services"]
        LLM["Multi-Provider LLM Gateway\n(OpenAI -> Groq -> Gemini -> Fallback)"]
        Toulmin["Toulmin 6-Part Engine\n(Directed SVG Graph)"]
        Swarm["3-Judge WSDC Panel\n(Matter / Manner / Method)"]
        Fact["FactCheckerAgent"]
        TTS["Voice Engine\n(edge-tts + sine WAV fallback)"]
        Fallacy["19-Fallacy Classifier"]
        LLM --> Toulmin
        LLM --> Swarm
        LLM --> Fact
        LLM --> Fallacy
    end

    subgraph Async ["Distributed Compute & Storage"]
        Redis[("Redis 7\nBroker & Cache")]
        Celery["Celery 5.4 Workers\n(audio / ai_agents / reports)"]
        PG[("PostgreSQL 16\nAlembic Managed")]
        Prom["Prometheus + Grafana"]
    end

    Client -->|Google / Email Sign-In| FB_Auth
    Client -->|Real-time Sync| FS
    Client -->|REST / WebSocket + JWT| API
    API --> Agents
    API -->|Enqueue Tasks| Redis
    Redis --> Celery
    Celery --> Agents
    API --> PG
    Celery --> PG
    Prom -->|Scrape /metrics| Metrics
```

---

## 📸 Platform UI & Output Screenshots

### 1. Landing Page & Feature Overview
> Modern cyber-editorial aesthetic featuring the 8-module suite, scoring matrix, and AI personas.

![Landing Hero](docs/screenshots/01_landing_hero.png)

---

### 2. Analysis Suite & Personas
> 8 core modules: Argument Mining, Logic Audit, Rebuttal Gen, Vocal Metrics, Simulation Engine, Weighted Scoring, Coaching Engine, and Analytics Dashboards.

![Analysis Suite Modules](docs/screenshots/02_analysis_suite_modules.png)
![Scoring & Personas](docs/screenshots/03_scoring_and_personas.png)

---

### 3. Authentication Flow
> Dual-mode authentication powered by **Firebase Authentication** (Google Sign-In & Email/Password with backend RS256 verification and automatic local JWT fallback), role-based access control (Learner, Debate Coach, Educator, Administrator), and brute-force lockout protection.

| Sign Up (`/signup`) | Login (`/login`) |
|:---:|:---:|
| ![Sign Up](docs/screenshots/04_signup.png) | ![Login](docs/screenshots/05_login.png) |

---

### 4. Interactive Dashboards & Session Management
> Real-time performance telemetry, session creation, baseline metrics, and history.

![Dashboard Overview](docs/screenshots/06_dashboard_overview.png)
![Create Practice Session](docs/screenshots/07_create_session.png)

---

### 5. Live AI Debate Simulation Terminal (`/simulation`)
> Multi-turn debate with real-time AI personas (*The Contrarian*, *The Academic*, *The Strategist*), live fallacy detection, rebuttal scoring, and automated coaching tips.

| Simulation Configuration | Live Debate Terminal (Output) |
|:---:|:---:|
| ![Simulation Setup](docs/screenshots/08_simulation_setup.png) | ![Simulation Terminal Output](docs/screenshots/09_simulation_debate_terminal.png) |

---

### 6. Vocal Metrics & Prosody Analysis (`/presentation`)
> Detailed speech evaluation computing Words Per Minute (WPM), filler-word density, confidence score, clarity, and engagement from audio files or transcripts.

| Audio / Transcript Submission | Analytical Output Metrics |
|:---:|:---:|
| ![Vocal Metrics Suite](docs/screenshots/10_vocal_metrics_suite.png) | ![Presentation Analysis Results](docs/screenshots/11_presentation_analysis_results.png) |

---

### 7. Exportable Reports & Verifiable Certificates (`/reports`)
> Downloadable multi-page ReportLab assessment PDFs, 4-sheet Excel workbooks (`Session Report`, `Argument Analyses`, `Simulation Turns`, `Coach Feedback`), personalized coaching plans, and verifiable credential tracking.

![Reports and Certificates](docs/screenshots/12_reports_and_certificates.png)

---

### 8. Realtime Alerts & System Notifications (`/notifications`)
> Categorized notifications for milestones, coaching feedback, and scheduled sessions.

![Alerts & Notifications](docs/screenshots/13_alerts_notifications.png)

---

### 9. Tournament Arena, Toulmin Graph & 3-Judge WSDC Swarm (`/arena`)
> Live competitive debating arena equipped with Stephen Toulmin 6-part structural argument deconstruction, real-time empirical fact verification, and an official 3-Judge WSDC/BP Adjudication Panel (Matter, Manner, Method).

| Toulmin 6-Part Structural Graph | Real-Time Fact & Citation Verifier |
|:---:|:---:|
| ![Toulmin Argument Graph](docs/screenshots/15_arena_toulmin_graph.png) | ![Empirical Fact Verifier](docs/screenshots/16_arena_fact_check.png) |

![Official 3-Judge WSDC Adjudication Ballot](docs/screenshots/17_arena_3judge_ballot.png)

---

### 10. Rhetorical Drill Gymnasium (`/drills`)
> Gamified rapid-fire training modules featuring 15-second Fallacy Blitz, 30-second Rebuttal Speed Runs, and live Cadence Metronome with WPM biofeedback.

| 15s Fallacy Blitz Challenge | Live Cadence Metronome & WPM Pacer |
|:---:|:---:|
| ![Fallacy Blitz Drill](docs/screenshots/18_drills_fallacy_blitz.png) | ![Cadence Metronome](docs/screenshots/19_drills_cadence_metronome.png) |

---

### 11. Platform Mission & Architectural Specification (`/about`)
> Interactive architectural blueprint detailing multi-agent adjudication swarms, Toulmin parsing, prosody metrics, and Kubernetes infrastructure.

![About & Architecture Page](docs/screenshots/20_about_architecture.png)

---

### 12. Interactive API Gateway Portal & Swagger Docs (`logos-ai-api.vercel.app`)
> 15 fully-featured Swagger REST API router endpoints with OpenAPI 3.0 schema definitions and a browser-friendly API Gateway launchpad.

| Interactive API Gateway Portal (`/`) | Swagger API Docs (`/docs`) |
|:---:|:---:|
| ![API Gateway Portal](docs/screenshots/21_api_gateway_portal.png) | ![Swagger API Docs](docs/screenshots/14_swagger_api_docs.png) |

---

## 🌟 Core Architectural Features

1. **Multi-Provider Real-Time LLM Gateway (`AI_PROVIDER=auto`)**:
   - Unified failover in [`backend/services/llm_gateway.py`](backend/services/llm_gateway.py): **OpenAI / OpenAI-compatible → Groq → Google Gemini → Deterministic Heuristic Fallback**.
   - **Zero API keys required** to run locally; add any single key (`GROQ_API_KEY`, `GEMINI_API_KEY`, or `OPENAI_API_KEY`) to activate live LLM calls across all engines with transparent `analysis_mode` reporting.
2. **Firebase Authentication & Cloud Firestore**:
   - **Google Sign-In** & **Email/Password** authentication via [`frontend/src/lib/firebase.js`](frontend/src/lib/firebase.js) and [`AuthCard.js`](frontend/src/components/AuthCard.js), exchanged for backend JWTs + rotating refresh tokens at `POST /api/v1/auth/firebase` (RS256 verified via `firebase-admin` or Google's public X.509 certificates).
   - Real-time client sync to **Cloud Firestore** ([`frontend/src/lib/firestore.js`](frontend/src/lib/firestore.js)) guarded by owner-isolated [`firestore.rules`](firestore.rules) (role self-escalation blocked, immutable metadata, valid session state transitions, public read-only certificate verification).
3. **Stephen Toulmin Argument Deconstruction Engine**:
   - Decomposes speeches into **Claim, Data (Grounds), Warrant, Backing, Qualifier, and Rebuttal**, scoring completeness before populating hints and rendering a real directed SVG dependency graph in `/arena`.
4. **Symmetric 3-Judge Tournament Adjudication Swarm**:
   - **Judge Matter**, **Judge Manner**, and **Judge Method** evaluate substantive depth, evidence, fallacies, responsiveness, and rhetoric across all rounds (LLM-backed when configured, symmetric unbiased heuristic fallback offline).
5. **Empirical Claim Audit & Canonical 19-Fallacy Taxonomy**:
   - *Ad Hominem, Straw Man, False Dilemma, Slippery Slope, Appeal to Authority, Circular Reasoning, Hasty Generalization, Red Herring, Post Hoc Ergo Propter Hoc, Bandwagon (Ad Populum), Tu Quoque (Whataboutism), Appeal to Emotion, Texas Sharpshooter, Genetic Fallacy, No True Scotsman, Non Sequitur, Appeal to Ignorance, Equivocation, Fallacy Fallacy*.
6. **Multi-Page ReportLab PDFs, 4-Sheet Excel & Async Celery Exports**:
   - Styled multi-page PDFs with horizontal score bars and `Page X of Y` footers ([`backend/services/pdf_generator.py`](backend/services/pdf_generator.py)).
   - 4-sheet `.xlsx` workbooks (`Session Report`, `Argument Analyses`, `Simulation Turns`, `Coach Feedback`).
   - Async Celery endpoints (`POST /api/v1/reports/export/pdf/{id}/async`, `GET /tasks/{task_id}`, `GET /tasks/{task_id}/download`) with safe inline fallback when Redis is unavailable.
7. **Live Non-Blocking Voice & Prosody Engine**:
   - FFmpeg/FFprobe RMS silence/pause/volume analysis with a stdlib **16-bit PCM WAV fallback** when FFmpeg is absent, offloaded via `asyncio.to_thread()`.
   - `edge-tts` neural opponent synthesis wired to `settings.TTS_VOICE_*` with a smooth 440 Hz sine-wave fallback WAV.
8. **Hardened Security, Scoring Integrity & Telemetry**:
   - Server-derived weighted scoring (`POST /api/v1/scoring/calculate` ignores client-supplied score values).
   - Authenticated fallacy/counterargument endpoints, `hmac.compare_digest` legacy hash check, bounded stale-evicting rate limiter (`TRUST_PROXY_HEADERS`), and rolling avg/p95 latency + availability tracking ([`backend/services/telemetry.py`](backend/services/telemetry.py)).
9. **Enterprise Migrations (Alembic + Versioned Runner)**:
   - Real idempotent baseline migration in `backend/alembic/versions/001_initial_schema.py` plus additive schema migrations v1–v4 (including Firebase identity columns on `users`).
10. **Multi-Stage Production Docker, Kubernetes & CI/CD**:
    - Build-time `NEXT_PUBLIC_API_BASE_URL` & `NEXT_PUBLIC_FIREBASE_*` args in `Dockerfile.frontend`.
    - Kubernetes StatefulSet (Postgres 20Gi PVC), Redis (2Gi PVC), HPA (2–10 replicas), zero-downtime `RollingUpdate`, internal-only `/metrics`, and aligned GHCR image URIs.
    - Multi-arch GHCR publishing (`linux/amd64,linux/arm64`) and blocking Trivy `CRITICAL` scans (`ignore-unfixed: true`).

---

## 🔌 Key API Endpoints

| Method | Endpoint | Engine / Service | Description |
|---|---|---|---|
| `POST` | `/api/v1/auth/firebase` | Firebase RS256 Verifier | Exchanges Firebase ID token (Google/Email) for backend JWT + refresh token |
| `POST` | `/api/v1/arena/toulmin/parse` | Toulmin Engine | Decomposes text into 6 Toulmin parts + directed graph + honest completeness % |
| `POST` | `/api/v1/arena/fact-check` | FactCheckerAgent | Audits empirical claims, attribution & plausibility |
| `POST` | `/api/v1/arena/match/adjudicate` | 3-Judge WSDC Swarm | Issues symmetric Matter/Manner/Method ballots (`65–88` scale) |
| `POST` | `/api/v1/arena/voice/synthesize` | Voice Engine (`edge-tts`) | Synthesizes persona opponent audio stream (`.mp3` / sine `.wav` fallback) |
| `POST` | `/api/v1/simulation/turn` | Simulation Engine | Generates 5-persona contextual rebuttals & 19-fallacy flags |
| `WS` | `/api/v1/simulation/ws/{session_id}` | Realtime WebSocket | Non-blocking (`asyncio.to_thread`) interactive debate sparring stream |
| `POST` | `/api/v1/presentation-analysis/analyze-audio` | Speech Engine | FFmpeg/WAV prosody: WPM, RMS volume, pause density & filler ratio |
| `POST` | `/api/v1/scoring/calculate` | Scoring Engine | Server-derived 5-dimension weighted score (blocks client forging) |
| `POST` | `/api/v1/reports/export/pdf/{id}/async` | Celery / ReportLab | Queues multi-page PDF compilation (sync fallback when Redis is absent) |
| `GET` | `/api/v1/reports/tasks/{task_id}` | Report Tasks | Polls async PDF compilation status (`/download` streams compiled PDF) |
| `GET` | `/metrics` | Prometheus | Internal OpenMetrics endpoint scraping HTTP latency & throughput |
| `GET` | `/health` | Operations | Live DB latency + configured LLM provider status |

---

## 🛠️ Technology Stack

| Layer | Technologies |
|---|---|
| **Frontend** | Next.js 14 (App Router), React 18, Vanilla CSS Design System (Liquid Glass & micro-animations), Lucide Icons |
| **Auth & Cloud Sync** | Firebase Authentication (Google Sign-In & Email/Password), Cloud Firestore (`firestore.rules` + `firestore.indexes.json`) |
| **Backend** | FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic, Uvicorn, WebSockets |
| **Distributed Tasks** | Celery 5.4, Redis 7.2 |
| **Databases** | PostgreSQL 16 (Production), SQLite (Local Fallback), Cloud Firestore (Client Sync), MongoDB (Optional Transcripts) |
| **AI / ML & LLM Gateway** | Unified `llm_gateway.py` (`AI_PROVIDER=auto`: OpenAI → Groq → Google Gemini → Heuristic Fallback), Toulmin Engine, 3-Judge WSDC Swarm, Heuristic Semantic Hashing |
| **Audio & Voice** | FFmpeg (with stdlib 16-bit PCM WAV fallback), Edge-TTS (with sine WAV fallback), Soundfile, Librosa (Optional) |
| **Reports** | ReportLab (PDF generation), OpenPyXL (Excel workbooks) |
| **Observability** | Prometheus, Grafana, prometheus-fastapi-instrumentator |
| **DevOps & K8s** | Docker Multi-stage, Docker Compose, Kubernetes (StatefulSet, Deployment, HPA, Ingress) |
| **CI / CD** | GitHub Actions (Ruff, Bandit SAST, Gitleaks, Trivy CVE scan, GHCR) |

---

## 🚀 Quick Start: Running Locally

### Prerequisites
* **Python 3.10+** (`python --version`)
* **Node.js 18+** & **npm** (`node --version`)
* **Git**
* *(Optional)* **Docker & Docker Compose** for running the full 7-container stack.

---

### Running via Docker Compose (Recommended Production Stack)

To run the complete production suite including PostgreSQL, Redis, Backend, Celery Worker, Frontend, Prometheus, and Grafana:

```bash
docker-compose up --build
```

Access services:
* **Frontend Application**: `http://localhost:3000`
* **Backend API & Swagger**: `http://localhost:8000/docs`
* **Prometheus Observability**: `http://localhost:9090`
* **Grafana Dashboards**: `http://localhost:3001` (admin / admin)

---

### Step 1: Backend Setup (Local Dev)

1. Open your terminal in the project root:
   ```powershell
   # Create and activate virtual environment
   python -m venv .venv
   
   # Windows:
   .venv\Scripts\Activate.ps1
   # macOS / Linux:
   source .venv/bin/activate

   # Install dependencies
   python -m pip install --upgrade pip
   python -m pip install -r backend/requirements.txt
   ```

2. Configure environment:
   ```powershell
   # Copy template (defaults work 100% offline out-of-the-box)
   cp backend/.env.example backend/.env
   ```

3. Run Alembic Database Migrations:
   ```powershell
   cd backend
   alembic upgrade head
   cd ..
   ```

4. Launch backend server:
   ```powershell
   python -m uvicorn main:app --app-dir backend --host 127.0.0.1 --port 8000 --reload
   ```
   * Backend Health: `http://localhost:8000/health`
   * Prometheus Metrics: `http://localhost:8000/metrics`
   * Swagger API Docs: `http://localhost:8000/docs`

5. *(Optional)* Start Celery Distributed Worker:
   ```powershell
   cd backend
   celery -A celery_app.celery_app worker --loglevel=info -Q default,audio,ai_agents,reports
   ```

---

### Step 2: Frontend Setup

1. Open a **new terminal window** in the project root:
   ```powershell
   cd frontend
   cp .env.local.example .env.local   # Configure API base URL & optional Firebase keys
   npm install
   npm run dev
   ```
2. Open your browser and navigate to:
   **`http://localhost:3000`**

---

### Step 3: Inspect Database Data (CLI Viewer)

We provide a built-in database inspection utility to view all 18 tables and records directly from your terminal:

```powershell
# List all tables, row counts, and columns
python backend/view_db.py

# View specific table data
python backend/view_db.py users
python backend/view_db.py debate_sessions
python backend/view_db.py simulation_turns
python backend/view_db.py presentation_metrics
python backend/view_db.py fallacy_logs

# Dump entire database summary
python backend/view_db.py all
```

---

## ☸️ Kubernetes Production Deployment

The platform includes production-ready manifests in [`k8s/`](k8s/) configured for declarative deployment, horizontal autoscaling, and TLS ingress:

```bash
# 1. Create dedicated namespace
kubectl apply -f k8s/namespace.yaml

# 2. Deploy secrets and environment config
kubectl apply -f k8s/configmap.yaml

# 3. Deploy stateful backing services (Postgres StatefulSet + PVC & Redis)
kubectl apply -f k8s/postgres.yaml

# 4. Deploy stateless microservices (FastAPI Backend with HPA & Celery Worker)
kubectl apply -f k8s/backend-deployment.yaml
kubectl apply -f k8s/celery-deployment.yaml

# 5. Deploy Ingress routing with automatic Let's Encrypt TLS
kubectl apply -f k8s/ingress.yaml
```

* **Horizontal Pod Autoscaling**: Backend scales dynamically from **2 to 10 replicas** based on CPU/Memory thresholds.
* **Storage Resilience**: PostgreSQL uses a `ReadWriteOnce` 20Gi PersistentVolumeClaim for transaction durability.
* **Zero-Downtime Rolling Updates**: Configured with `maxUnavailable: 0` and `maxSurge: 1`.

---

## 🔄 CI/CD Pipeline & Security

Automated multi-stage pipelines in [`.github/workflows/`](.github/workflows/) enforce quality, security, and supply-chain integrity on every push and pull request:

| Stage | Tooling | Scope |
|---|---|---|
| **Linting & Code Quality** | `ruff` | Fast, deterministic Python syntax & formatting enforcement |
| **Static Security (SAST)** | `bandit` | Automated security vulnerability scanning across backend AST |
| **Secret Detection** | `gitleaks` | Detects accidentally committed API keys, tokens, or credentials |
| **Automated Testing** | `pytest` + `unittest` | Runs offline AI/ML tests, Toulmin engine tests & coverage reports |
| **Frontend Production Build** | `next build` | Compiles and validates all 15 static and dynamic Next.js routes |
| **Container CVE Scan** | `trivy` | Scans production Docker container images for OS/package CVEs |
| **Container Registry** | `GHCR` (GitHub Packages) | Automated multi-arch buildx publishing on releases |

---

## 📁 Repository Structure

```
agentic-ai-debate-coach/
├── backend/
│   ├── routers/                # 15 Microservice REST API Routers
│   │   ├── arena.py                # Toulmin, 3-Judge Swarm, Fact-Checker & Voice API
│   │   ├── argument_analysis.py
│   │   ├── auth.py                 # Local JWT + POST /api/v1/auth/firebase exchange
│   │   ├── coaching.py
│   │   ├── counterarguments.py
│   │   ├── dashboards.py           # Learner, Coach, Educator & Admin telemetry
│   │   ├── fallacy_detection.py
│   │   ├── feedback.py
│   │   ├── notifications.py
│   │   ├── presentation_analysis.py
│   │   ├── reports.py              # ReportLab PDF, 4-sheet Excel & async tasks
│   │   ├── scoring.py              # Server-derived weighted scoring
│   │   ├── sessions.py
│   │   ├── simulation.py           # REST + non-blocking WebSocket sparring
│   │   └── workflows.py
│   ├── services/               # Core AI, LLM, Speech, Swarm & Security Engines
│   │   ├── agent_swarm.py      # Symmetric 3-Judge WSDC/BP Panel & FactCheckerAgent
│   │   ├── ai_engine.py        # 19-fallacy classifier & Persona engine
│   │   ├── firebase_auth.py    # RS256 Firebase ID token verification
│   │   ├── llm_gateway.py      # OpenAI -> Groq -> Gemini -> heuristic cascade
│   │   ├── pdf_generator.py    # Multi-page ReportLab PDF builder
│   │   ├── security.py
│   │   ├── speech_engine.py    # FFmpeg + stdlib 16-bit PCM WAV fallback
│   │   ├── telemetry.py        # Rolling avg/p95 latency & availability metrics
│   │   ├── toulmin_engine.py   # Stephen Toulmin 6-component argument engine
│   │   └── voice_engine.py     # Edge-TTS neural voice & sine-wave WAV fallback
│   ├── tests/                  # Arena, Firebase Auth & Dashboards/Reports pytest suites
│   ├── alembic/                # Version-controlled database migrations
│   ├── celery_app.py           # Celery distributed task routing & app instance
│   ├── config.py               # Settings & Pydantic env validation
│   ├── database.py             # SQLite/PostgreSQL/MongoDB engine
│   ├── main.py                 # FastAPI entrypoint + Prometheus /metrics & /health
│   ├── middleware.py           # Security headers & bounded evicting rate limiter
│   ├── migrations.py           # Additive SQLite/DB schema migrations (v1–v4)
│   ├── models.py               # SQLAlchemy ORM database models
│   ├── schemas.py              # Pydantic request/response schemas
│   ├── tasks.py                # Distributed async Celery workers (audio/ai/reports)
│   ├── view_db.py              # Built-in database CLI inspection tool
│   └── requirements.txt        # Python backend dependencies
├── frontend/
│   ├── src/
│   │   ├── app/                # Next.js App Router pages (15 compiled routes)
│   │   │   ├── about/          # Platform architecture & mission overview
│   │   │   ├── arena/          # Tournament Arena, SVG Toulmin Graph & Judge Panel
│   │   │   ├── auth/           # Shared auth callback/flow route
│   │   │   ├── dashboard/      # 4-role real-time analytics dashboards
│   │   │   ├── drills/         # Rhetorical Gymnasium (Fallacy Blitz, Cadence Metronome)
│   │   │   ├── login/          # Firebase Google / Email & local JWT login
│   │   │   ├── notifications/  # Alert stream
│   │   │   ├── presentation/   # Vocal metrics suite
│   │   │   ├── reports/        # Multi-page PDF/XLSX export & verification
│   │   │   ├── signup/         # Account registration
│   │   │   ├── simulation/     # 5-persona AI debate terminal with TTS
│   │   │   ├── globals.css     # Liquid-glass design system & micro-animations
│   │   │   ├── layout.js       # Global layout, aurora background & PageMotion
│   │   │   └── page.js         # Landing page with animated HeroTerminal
│   │   ├── components/         # AuthCard, Footer, HeroTerminal, Navbar, PageMotion
│   │   └── lib/                # api.js, firebase.js, firestore.js
│   ├── .env.local.example      # Frontend API & Firebase config template
│   └── package.json
├── k8s/                        # Production Kubernetes Manifests (StatefulSet, HPA, Ingress)
├── monitoring/                 # Prometheus & Grafana scrape configs
├── .github/workflows/          # Enterprise CI/CD pipelines (SAST, CVE, Lint, Buildx)
├── ai-ml/                      # Standalone AI/ML subservice (19-fallacy taxonomy)
│   ├── app/                    # Multi-provider LLM routing (Groq/Gemini/Local)
│   └── tests/                  # Offline pytest suite (24/24) & demo scripts
├── docs/
│   └── screenshots/            # High-resolution UI & output captures
├── .firebaserc                 # Firebase project alias (agentic-ai-debate-coach)
├── firebase.json               # Firebase Auth & Firestore deployment config
├── firestore.rules             # Owner-isolated Cloud Firestore security rules
├── firestore.indexes.json      # Cloud Firestore composite indexes
├── docker-compose.yml          # 7-container production orchestration
├── Dockerfile.backend          # Hardened multi-stage non-root backend image
├── Dockerfile.frontend         # Multi-stage optimized Next.js production image
├── BACKEND_AIML_ANALYSIS.md    # Historical baseline audit + 2026-12 upgrade notes
├── LOCAL_RUN_GUIDE.md          # Step-by-step local run, Firebase & LLM guide
├── ruff.toml                   # Ruff linting configuration
└── README.md
```

---

## 🧪 Testing & Validation

All **55 automated tests** pass across unit, integration, Firebase, Dashboard/Report, AI/ML, and live HTTP smoke suites:

```powershell
# 1. Standalone AI/ML offline suite (all 19 fallacies) — 24/24 passed
python -m pytest -q ai-ml/tests/test_offline.py

# 2. Toulmin Engine, 3-Judge Swarm & Voice Synthesis — 4/4 passed
python backend/tests/test_arena_engines.py

# 3. Firebase Auth RS256 exchange & migration v4 — 4/4 passed
PYTHONPATH=backend python -m pytest -q backend/tests/test_firebase_auth.py

# 4. Dashboards (all 4 roles) + ReportLab PDF / 4-sheet Excel / async fallback — 5/5 passed
PYTHONPATH=backend python -m pytest -q backend/tests/test_dashboards_and_reports.py

# 5. Core backend integration tests — 11/11 passed
PYTHONPATH=backend python -m pytest -q backend/test_ai_backend.py

# 6. Live HTTP smoke test (with uvicorn running on :8000) — 7/7 passed
$env:BASE_URL="http://127.0.0.1:8000"; $env:RUN_LIVE_API_TESTS="1"; python -m unittest backend/test_api.py -v

# 7. Next.js Frontend Production Build (15/15 static routes)
npm run build --prefix frontend
```

---

## 📄 License
This project is licensed under the **MIT License** - see the [LICENSE](LICENSE) file for details.

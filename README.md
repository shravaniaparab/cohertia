# Cohertia

**Find your team. Build something real. Prove your abilities. Get hired — individually or together.**

Cohertia is an AI-powered hackathon team formation, skill verification, and whole-team recruitment platform built with FastAPI, SQLite, NumPy/SciPy, and React + TypeScript.

## Core Capabilities

1. **Intelligent & Dynamic User Profiling** (`backend/app/routers/users.py`, `backend/app/services/profile_evolution.py`)
   - Technical and non-technical skills with self-reported ratings vs. evidence-backed verified levels and confidence scores (`0.0–1.0`).
   - GitHub integration (`backend/app/services/github_integration.py`), time zone, availability hours, communication/working/leadership preferences, and employment preferences.
   - Privacy/visibility controls (`public`, `recruiters_only`, `team_only`, `private`) and shareable evidence portfolios.

2. **AI-Powered Complementary Team Formation** (`backend/app/services/team_formation.py`)
   - Multi-objective optimization balancing **skill complementarity**, **personal/leadership compatibility**, **exact UTC working-hour overlap**, **prior collaboration graph edges**, and **verified proficiency**.
   - Transparent score breakdowns, track coverage radar, and diversity-aware recommendations.

3. **Hackathon & Project Ecosystem + Team Workspaces** (`backend/app/routers/hackathons.py`, `backend/app/routers/teams.py`)
   - Platform problems, industry-sponsored challenges, research tracks, external hackathons, and custom ideas.
   - AI-personalized problem recommendations per team.
   - Full team workspaces: coding & non-coding tasks, milestones, team chat, markdown docs, GitHub/submission tracking with reproducibility scoring, and peer evaluations.

4. **Automated Skill Verification & Anti-Fraud Engine** (`backend/app/services/verification.py`)
   - Evaluates code quality, tests, PR reviews, and non-coding contributions (UX research, specs, QA reproducibility).
   - Flags commit-count inflation, deadline burst activity, boilerplate/plagiarism similarity, and unsubstantiated self-claims.
   - Includes a **Human Review Dispute Queue** (`POST /api/verification/disputes/{id}/resolve`) with full audit logging.

5. **Personalised Job Matching & Consent-Gated Whole-Team Recruitment** (`backend/app/services/matching.py`, `backend/app/routers/recruitment.py`)
   - Explains why opportunities match, highlights missing qualifications, and links gaps to open hackathons.
   - Enables employers to discover and hire established teams (subject to every member's explicit consent) with **Blind-Credential Mode** for bias-resistant screening.

## Running Locally

### Backend (FastAPI)
```powershell
pip install -r backend/requirements.txt
uvicorn backend.app.main:app --reload --port 8000
```

### Frontend (Vite + React + TypeScript)
```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` (Vite proxies `/api/*` to `http://127.0.0.1:8000`).

### Verification Tests
```powershell
python -m unittest discover -s backend/tests -v
```

# EvalAI

An AI-powered academic assessment & evaluation platform with a FastAPI backend, persistent relational database, server-side PDF storage with Tesseract OCR, optional Google Gemini LLM grading (with deterministic fallback), real-time SSE sync, and JWT/RBAC security.

## Tech Stack
- **Frontend:** React 19, React Router 7, Recharts 3, Vite 8
- **Backend:** FastAPI (Python 3.12), SQLAlchemy ORM
- **Database:** SQLite (zero-config default) or PostgreSQL / Supabase via `DATABASE_URL`
- **File Storage:** Server-side disk storage (`backend/uploads/`) with PDF magic-byte validation
- **AI & OCR:** Google Gemini API (`GEMINI_API_KEY`, optional fallback to rule-based rubric scorer), PyMuPDF + Tesseract OCR
- **Auth & Real-Time:** `scrypt` password hashing, HS256 JWT tokens, Server-Sent Events (`/api/events`)

## Setup

### 1. Backend
Requires Python 3.10+ and optionally `tesseract-ocr` for scanned/handwritten PDF OCR.

```bash
cd backend
python -m venv venv
# Linux/macOS:
source venv/bin/activate
# Windows (Git Bash):
# source venv/Scripts/activate
pip install -r requirements.txt
cp .env.example .env  # Optional: add GEMINI_API_KEY or Supabase DATABASE_URL
python -m uvicorn main:app --reload
```

Verify live system status at `http://localhost:8000/api/system/status` (or Swagger docs at `http://localhost:8000/docs`).

### 2. Frontend
```bash
cd frontend
npm install
npm run dev
```

Vite automatically proxies `/api/*` requests to `http://127.0.0.1:8000`.

## Demo Credentials
- **Teacher A:** `teacher@college.edu` / `teacher123`
- **Teacher B:** `teacherb@college.edu` / `teacher123`
- **Student (ENTC-A):** `ET202-041` / `student123`
- **Student (CS-B):** `CS202-015` / `student123`

## Tests
```bash
# Backend end-to-end test suite (includes real Tesseract OCR test)
cd backend && python3 test_backend_e2e.py

# Frontend production build
cd frontend && npm run build
```

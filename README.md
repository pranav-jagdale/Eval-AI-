# EvalAI

An AI-based assignment evaluation system that reads submissions with OCR and evaluates them using Google Gemini.

## Tech Stack
- **Frontend:** React
- **Backend:** FastAPI (Python)
- **Database:** PostgreSQL (Supabase)
- **AI and OCR:** Google Gemini, Tesseract OCR

## Setup

Requires Python, Node.js, Tesseract OCR, a Supabase project and a Gemini API key.
Add your keys to local `.env` files. Do not commit them.

### Backend (Git Bash)
```bash
cd backend
python -m venv venv
source venv/Scripts/activate
pip install -r requirements.txt
python -m uvicorn main:app --reload
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```

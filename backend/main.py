import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database import SessionLocal, init_db
from app.events import event_bus
from app.routers import analytics, assessments, auth, evaluations, exams, files, notifications, submissions, system
from app.seed import seed_demo_users


@asynccontextmanager
async def lifespan(_app: FastAPI):
    event_bus.bind_loop(asyncio.get_running_loop())
    init_db()
    db = SessionLocal()
    try:
        seed_demo_users(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title="EvalAI API",
    description="Backend API for EvalAI - AI-Powered Academic Assessment Platform",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(system.router)
app.include_router(auth.router)
app.include_router(files.router)
app.include_router(assessments.router)
app.include_router(submissions.router)
app.include_router(evaluations.router)
app.include_router(notifications.router)
app.include_router(analytics.router)
app.include_router(exams.router)


@app.get("/")
def home():
    return {
        "message": "EvalAI API is running",
        "version": "2.0.0",
        "status": "success",
        "docs": "/docs",
        "health": "/api/system/status",
    }
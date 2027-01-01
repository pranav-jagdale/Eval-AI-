import asyncio
import json

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..events import event_bus
from ..models import Assessment, StoredFile, Submission, User
from ..security import get_current_user
from ..services.evaluator import get_llm_status
from ..services.pdf_ocr import get_ocr_status
from ..storage import storage_usage_summary

router = APIRouter(prefix="/api", tags=["system"])


@router.get("/system/status")
def system_status(db: Session = Depends(get_db)):
    return {
        "status": "ok",
        "database": {
            "dialect": settings.db_dialect,
            "connected": True,
            "users": db.query(User).count(),
            "assessments": db.query(Assessment).count(),
            "submissions": db.query(Submission).count(),
            "storedFiles": db.query(StoredFile).count(),
        },
        "storage": storage_usage_summary(),
        "ocr": get_ocr_status(),
        "llm": get_llm_status(),
        "realtime": {
            "protocol": "sse",
            "endpoint": "/api/events",
            "connectedClients": event_bus.subscriber_count,
        },
        "security": {
            "auth": "JWT (HS256) + scrypt password hashing",
            "rbac": "server-enforced teacher/student isolation",
            "referenceAnswerProtection": "stripped server-side from student API responses",
        },
    }


@router.get("/events")
async def sse_events(request: Request, _user: User = Depends(get_current_user)):
    """Server-Sent Events stream for real-time cross-tab and multi-device sync."""
    queue = await event_bus.subscribe()

    async def generator():
        elapsed = 0.0
        try:
            hello = json.dumps({"type": "connected", "payload": {"clients": event_bus.subscriber_count}})
            yield f"data: {hello}\n\n"
            while True:
                if await request.is_disconnected():
                    break
                try:
                    msg = await asyncio.wait_for(queue.get(), timeout=2.0)
                    elapsed = 0.0
                    yield f"data: {msg}\n\n"
                except asyncio.TimeoutError:
                    elapsed += 2.0
                    if elapsed >= 14.0:
                        elapsed = 0.0
                        yield ": keepalive\n\n"
        finally:
            event_bus.unsubscribe(queue)

    return StreamingResponse(
        generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )

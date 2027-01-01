from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Notification, User
from ..security import get_current_user

router = APIRouter(prefix="/api/notifications", tags=["notifications"])


def _is_expired(due_date: str | None, due_time: str | None) -> bool:
    if not due_date:
        return False
    try:
        due = datetime.strptime(f"{due_date.strip()} {(due_time or '23:59').strip()}", "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc)
        return datetime.now(timezone.utc) >= due
    except ValueError:
        return False


def _serialize(n: Notification) -> dict:
    return {
        "id": n.id,
        "assessmentId": n.assessment_id,
        "examType": n.exam_type,
        "kind": n.kind,
        "title": n.title,
        "message": n.message,
        "targetPath": n.target_path,
        "dueDate": n.due_date,
        "dueTime": n.due_time,
        "isRead": bool(n.is_read),
        "createdAt": n.created_at.isoformat() if n.created_at else None,
    }


@router.get("")
def list_notifications(
    includeExpired: bool = False,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(Notification)
        .filter(Notification.user_id == user.id)
        .order_by(Notification.created_at.desc())
        .all()
    )
    items = []
    for n in rows:
        expired = n.kind == "assignment_published" and _is_expired(n.due_date, n.due_time)
        if expired and not includeExpired:
            continue
        item = _serialize(n)
        item["expired"] = expired
        items.append(item)

    unread = sum(1 for item in items if not item["isRead"] and not item.get("expired"))
    return {"notifications": items, "unreadCount": unread}


@router.post("/{notification_id}/read")
def mark_read(
    notification_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    notif = db.query(Notification).filter(Notification.id == notification_id).first()
    if not notif:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found.")
    if notif.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot modify another user's notification.")
    notif.is_read = True
    db.commit()
    return {"notification": _serialize(notif)}


@router.post("/read-all")
def mark_all_read(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.query(Notification).filter(Notification.user_id == user.id, Notification.is_read.is_(False)).update({"is_read": True})
    db.commit()
    return {"status": "ok"}

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from ..database import get_db
from ..events import event_bus
from ..models import Assessment, Notification, StoredFile, User
from ..schemas import (
    AssessmentCreateRequest,
    AssessmentUpdateRequest,
    assessment_to_student_dict,
    assessment_to_teacher_dict,
)
from ..security import get_current_user, require_teacher
from ..storage import save_uploaded_pdf

router = APIRouter(prefix="/api/assessments", tags=["assessments"])


def _ensure_targeted_notifications(assessment: Assessment, db: Session) -> int:
    eligible_students = (
        db.query(User)
        .filter(
            User.role == "student",
            User.is_active.is_(True),
            User.branch == assessment.branch,
            User.division == assessment.division,
        )
        .all()
    )
    created = 0
    for stu in eligible_students:
        notif_id = f"notif-assignment-{assessment.id}-{stu.id}"
        exists = db.query(Notification).filter(Notification.id == notif_id).first()
        if not exists:
            db.add(
                Notification(
                    id=notif_id,
                    user_id=stu.id,
                    assessment_id=assessment.id,
                    kind="assignment_published",
                    title=f"New Assignment: {assessment.title}",
                    message=f"{assessment.subject_name} ({assessment.course_code}) · Due {assessment.due_date} {assessment.due_time}",
                    target_path=f"/student/assignments/{assessment.id}",
                    due_date=assessment.due_date,
                    due_time=assessment.due_time,
                    is_read=False,
                )
            )
            created += 1
    return created


def _validate_teacher_file(file_id: str | None, teacher: User, db: Session) -> StoredFile | None:
    if not file_id:
        return None
    rec = db.query(StoredFile).filter(StoredFile.id == file_id).first()
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Referenced file {file_id} not found.")
    if rec.owner_teacher_id and rec.owner_teacher_id != teacher.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot attach another teacher's file.")
    return rec


@router.get("")
def list_assessments(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.role == "teacher":
        rows = (
            db.query(Assessment)
            .filter(Assessment.created_by_teacher_id == user.id)
            .order_by(Assessment.created_at.desc())
            .all()
        )
        return {"assessments": [assessment_to_teacher_dict(a) for a in rows]}

    # Students ONLY receive Published assessments targeted to their exact branch & division.
    rows = (
        db.query(Assessment)
        .filter(
            Assessment.status == "Published",
            Assessment.branch == user.branch,
            Assessment.division == user.division,
        )
        .order_by(Assessment.published_at.desc(), Assessment.created_at.desc())
        .all()
    )
    return {"assessments": [assessment_to_student_dict(a) for a in rows]}


@router.get("/{assessment_id}")
def get_assessment(assessment_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    asg = db.query(Assessment).filter(Assessment.id == assessment_id).first()
    if not asg:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assessment not found.")

    if user.role == "teacher":
        if asg.created_by_teacher_id != user.id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You do not own this assessment.")
        return {"assessment": assessment_to_teacher_dict(asg)}

    # Student targeting & draft protection
    if asg.status != "Published" or asg.branch != user.branch or asg.division != user.division:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="This assignment is not available to your division.")
    return {"assessment": assessment_to_student_dict(asg)}


@router.post("", status_code=status.HTTP_201_CREATED)
def create_assessment(
    payload: AssessmentCreateRequest,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    if payload.rubric:
        rubric_sum = round(sum(float(r.get("marks") or 0) for r in payload.rubric), 2)
        if abs(rubric_sum - payload.totalMarks) > 0.01:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Rubric marks sum ({rubric_sum}) must equal total marks ({payload.totalMarks}).",
            )

    qp = _validate_teacher_file(payload.questionPaperFileId, teacher, db)
    ref = _validate_teacher_file(payload.referenceAnswerFileId, teacher, db)

    ref_text = (payload.referenceAnswer or "").strip()
    if not ref_text and ref and ref.extracted_text:
        ref_text = ref.extracted_text

    now = datetime.now(timezone.utc)
    asg_id = f"asg-{uuid.uuid4().hex[:12]}"
    asg = Assessment(
        id=asg_id,
        created_by_teacher_id=teacher.id,
        assessment_category=payload.assessmentCategory.strip(),
        title=payload.title.strip(),
        subject_name=payload.subjectName.strip(),
        course_code=payload.courseCode.strip(),
        branch=payload.branch.strip(),
        division=payload.division.strip(),
        academic_year=payload.academicYear.strip(),
        assignment_type=payload.assignmentType.strip(),
        total_marks=int(payload.totalMarks),
        due_date=payload.dueDate.strip(),
        due_time=payload.dueTime.strip(),
        description=payload.description.strip(),
        rubric=payload.rubric or [],
        ai_enabled=payload.aiEnabled,
        features=payload.features or {},
        reference_answer_text=ref_text,
        question_paper_file_id=qp.id if qp else None,
        reference_answer_file_id=ref.id if ref else None,
        status="Published" if payload.publish else "Draft",
        published_at=now if payload.publish else None,
    )
    db.add(asg)
    db.flush()

    notified = 0
    if payload.publish:
        notified = _ensure_targeted_notifications(asg, db)

    db.commit()
    db.refresh(asg)

    event_bus.publish(
        "assessment.published" if payload.publish else "assessment.created",
        {"assessmentId": asg.id, "branch": asg.branch, "division": asg.division, "notifiedCount": notified},
    )
    return {"assessment": assessment_to_teacher_dict(asg), "notifiedCount": notified}


@router.patch("/{assessment_id}")
def update_assessment(
    assessment_id: str,
    payload: AssessmentUpdateRequest,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    asg = db.query(Assessment).filter(Assessment.id == assessment_id).first()
    if not asg:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assessment not found.")
    if asg.created_by_teacher_id != teacher.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You do not own this assessment.")

    updates = payload.model_dump(exclude_unset=True)
    field_map = {
        "title": "title",
        "subjectName": "subject_name",
        "courseCode": "course_code",
        "branch": "branch",
        "division": "division",
        "academicYear": "academic_year",
        "assignmentType": "assignment_type",
        "totalMarks": "total_marks",
        "dueDate": "due_date",
        "dueTime": "due_time",
        "description": "description",
        "rubric": "rubric",
        "referenceAnswer": "reference_answer_text",
        "aiEnabled": "ai_enabled",
        "features": "features",
    }
    for key, attr in field_map.items():
        if key in updates:
            setattr(asg, attr, updates[key])
    if "questionPaperFileId" in updates:
        qp = _validate_teacher_file(updates["questionPaperFileId"], teacher, db)
        asg.question_paper_file_id = qp.id if qp else None
    if "referenceAnswerFileId" in updates:
        ref = _validate_teacher_file(updates["referenceAnswerFileId"], teacher, db)
        asg.reference_answer_file_id = ref.id if ref else None
        if ref and ref.extracted_text and not updates.get("referenceAnswer"):
            asg.reference_answer_text = ref.extracted_text

    db.commit()
    db.refresh(asg)
    event_bus.publish("assessment.updated", {"assessmentId": asg.id})
    return {"assessment": assessment_to_teacher_dict(asg)}


@router.post("/{assessment_id}/publish")
def publish_assessment(
    assessment_id: str,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    asg = db.query(Assessment).filter(Assessment.id == assessment_id).first()
    if not asg:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assessment not found.")
    if asg.created_by_teacher_id != teacher.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You do not own this assessment.")

    asg.status = "Published"
    if not asg.published_at:
        asg.published_at = datetime.now(timezone.utc)
    notified = _ensure_targeted_notifications(asg, db)
    db.commit()
    db.refresh(asg)

    event_bus.publish(
        "assessment.published",
        {"assessmentId": asg.id, "branch": asg.branch, "division": asg.division, "notifiedCount": notified},
    )
    return {"assessment": assessment_to_teacher_dict(asg), "notifiedCount": notified}


@router.post("/{assessment_id}/files")
async def attach_assessment_pdf(
    assessment_id: str,
    kind: str = Form(...),  # question_paper | reference_answer
    file: UploadFile = File(...),
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    asg = db.query(Assessment).filter(Assessment.id == assessment_id).first()
    if not asg:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assessment not found.")
    if asg.created_by_teacher_id != teacher.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You do not own this assessment.")
    if kind not in ("question_paper", "reference_answer"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="kind must be question_paper or reference_answer.")

    record = await save_uploaded_pdf(
        file,
        purpose=kind,
        uploader=teacher,
        db=db,
        owner_teacher_id=teacher.id,
        extract_text=True,
    )
    if kind == "question_paper":
        asg.question_paper_file_id = record.id
    else:
        asg.reference_answer_file_id = record.id
        if record.extracted_text:
            asg.reference_answer_text = record.extracted_text

    db.commit()
    db.refresh(asg)
    event_bus.publish("assessment.updated", {"assessmentId": asg.id})
    return {"assessment": assessment_to_teacher_dict(asg)}


@router.delete("/{assessment_id}")
def delete_assessment(
    assessment_id: str,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    asg = db.query(Assessment).filter(Assessment.id == assessment_id).first()
    if not asg:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assessment not found.")
    if asg.created_by_teacher_id != teacher.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You do not own this assessment.")

    db.delete(asg)
    db.commit()
    event_bus.publish("assessment.deleted", {"assessmentId": assessment_id})
    return {"status": "deleted", "id": assessment_id}

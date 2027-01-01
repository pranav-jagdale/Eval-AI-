from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from ..database import get_db
from ..events import event_bus
from ..models import Assessment, Submission, User
from ..schemas import submission_to_dict
from ..security import get_current_user, normalize_roll, require_student, require_teacher
from ..storage import save_uploaded_pdf

router = APIRouter(prefix="/api/submissions", tags=["submissions"])


def _is_past_due(due_date: str, due_time: str) -> bool:
    try:
        dt_str = f"{due_date.strip()} {(due_time or '23:59').strip()}"
        due = datetime.strptime(dt_str, "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc)
        return datetime.now(timezone.utc) > due
    except ValueError:
        return False


@router.get("")
def list_submissions(
    assessmentId: Optional[str] = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user.role == "teacher":
        query = db.query(Submission).join(Assessment).filter(Assessment.created_by_teacher_id == user.id)
        if assessmentId:
            query = query.filter(Submission.assessment_id == assessmentId)
        rows = query.order_by(Submission.submitted_at.desc()).all()
        return {"submissions": [submission_to_dict(s, for_student=False) for s in rows]}

    query = db.query(Submission).filter(Submission.student_id == user.id)
    if assessmentId:
        query = query.filter(Submission.assessment_id == assessmentId)
    rows = query.order_by(Submission.submitted_at.desc()).all()
    return {"submissions": [submission_to_dict(s, for_student=True) for s in rows]}


@router.get("/{submission_id}")
def get_submission(
    submission_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    sub = db.query(Submission).filter(Submission.id == submission_id).first()
    if not sub:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Submission not found.")
    if user.role == "teacher":
        if not sub.assessment or sub.assessment.created_by_teacher_id != user.id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You do not own this assessment's submissions.")
        return {"submission": submission_to_dict(sub, for_student=False)}

    if sub.student_id != user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only view your own submissions.")
    return {"submission": submission_to_dict(sub, for_student=True)}


@router.post("/upload", status_code=status.HTTP_201_CREATED)
async def submit_assignment_pdf(
    assessmentId: str = Form(...),
    file: UploadFile = File(...),
    student: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    asg = db.query(Assessment).filter(Assessment.id == assessmentId).first()
    if not asg or asg.status != "Published":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Published assignment not found.")
    if asg.branch != student.branch or asg.division != student.division:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="This assignment is not targeted to your division.")

    stored = await save_uploaded_pdf(
        file,
        purpose="student_submission",
        uploader=student,
        db=db,
        owner_teacher_id=asg.created_by_teacher_id,
        owner_student_id=student.id,
        extract_text=True,
    )

    late = _is_past_due(asg.due_date, asg.due_time)
    now = datetime.now(timezone.utc)
    sub_id = f"submission-{asg.id}-{student.id}"
    sub = db.query(Submission).filter(Submission.id == sub_id).first()

    if sub:
        sub.answer_file_id = stored.id
        sub.extracted_text = stored.extracted_text
        sub.extraction_method = stored.extraction_method
        sub.extraction_warning = stored.extraction_warning
        sub.is_late = late
        sub.status = "Late / Failed" if late else "Submitted"
        sub.submitted_at = now
        sub.evaluation_results = {}
        sub.approved = False
        sub.result_published = False
        sub.final_score = 0.0 if late else None
        sub.final_percentage = 0.0 if late else None
        sub.final_grade = "F" if late else None
    else:
        sub = Submission(
            id=sub_id,
            assessment_id=asg.id,
            student_id=student.id,
            answer_file_id=stored.id,
            extracted_text=stored.extracted_text,
            extraction_method=stored.extraction_method,
            extraction_warning=stored.extraction_warning,
            is_late=late,
            status="Late / Failed" if late else "Submitted",
            submitted_at=now,
            final_score=0.0 if late else None,
            final_percentage=0.0 if late else None,
            final_grade="F" if late else None,
        )
        db.add(sub)

    db.commit()
    db.refresh(sub)

    event_bus.publish(
        "submission.created",
        {"assessmentId": asg.id, "submissionId": sub.id, "studentId": student.id},
    )
    return {"submission": submission_to_dict(sub, for_student=True)}


@router.post("/bulk-upload", status_code=status.HTTP_201_CREATED)
async def bulk_upload_submissions(
    assessmentId: str = Form(...),
    files: list[UploadFile] = File(...),
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    asg = db.query(Assessment).filter(Assessment.id == assessmentId).first()
    if not asg:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assessment not found.")
    if asg.created_by_teacher_id != teacher.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You do not own this assessment.")

    eligible = (
        db.query(User)
        .filter(User.role == "student", User.branch == asg.branch, User.division == asg.division)
        .all()
    )
    by_roll = {normalize_roll(s.roll or ""): s for s in eligible}

    results = []
    errors = []
    for upload in files:
        fname = upload.filename or ""
        norm_fname = normalize_roll(fname.rsplit(".", 1)[0])
        matched_student = None
        for roll_key, stu in by_roll.items():
            if roll_key and roll_key in norm_fname:
                matched_student = stu
                break
        if not matched_student:
            errors.append({"filename": fname, "error": "Could not match student roll number in filename."})
            continue

        stored = await save_uploaded_pdf(
            upload,
            purpose="student_submission",
            uploader=teacher,
            db=db,
            owner_teacher_id=teacher.id,
            owner_student_id=matched_student.id,
            extract_text=True,
        )
        sub_id = f"submission-{asg.id}-{matched_student.id}"
        sub = db.query(Submission).filter(Submission.id == sub_id).first()
        now = datetime.now(timezone.utc)
        if sub:
            sub.answer_file_id = stored.id
            sub.extracted_text = stored.extracted_text
            sub.extraction_method = stored.extraction_method
            sub.extraction_warning = stored.extraction_warning
            sub.status = "Submitted"
            sub.submitted_at = now
        else:
            sub = Submission(
                id=sub_id,
                assessment_id=asg.id,
                student_id=matched_student.id,
                answer_file_id=stored.id,
                extracted_text=stored.extracted_text,
                extraction_method=stored.extraction_method,
                extraction_warning=stored.extraction_warning,
                status="Submitted",
                submitted_at=now,
            )
            db.add(sub)
        db.flush()
        results.append(submission_to_dict(sub, for_student=False))

    db.commit()
    if results:
        event_bus.publish("submission.bulk_created", {"assessmentId": asg.id, "count": len(results)})
    return {"uploaded": results, "errors": errors}

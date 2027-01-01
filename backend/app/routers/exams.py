import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from ..database import get_db
from ..events import event_bus
from ..models import ExamRecord, ExamSubmission, Notification, User
from ..schemas import EvaluateRequest, ExamUpsertRequest, file_to_metadata
from ..security import get_current_user, require_teacher
from ..services.evaluator import evaluate_submission_content
from ..storage import save_uploaded_pdf

router = APIRouter(prefix="/api/exams", tags=["exams"])


def _validate_type(exam_type: str) -> str:
    t = exam_type.strip().lower().replace("-", "")
    if t not in ("insem", "endsem"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="exam_type must be insem or endsem.")
    return t


def _exam_to_dict(exam: ExamRecord, *, for_student: bool = False) -> dict:
    data = {
        "id": exam.id,
        "examType": exam.exam_type,
        "title": exam.title,
        "subjectName": exam.subject_name,
        "courseCode": exam.course_code,
        "branch": exam.branch,
        "division": exam.division,
        "totalMarks": exam.total_marks,
        "examDate": exam.exam_date,
        "rubric": exam.rubric or [],
        "status": exam.status,
        "resultsPublished": bool(exam.results_published),
        "publishedAt": exam.published_at.isoformat() if exam.published_at else None,
        "metadata": exam.metadata_json or {},
    }
    if not for_student:
        data["createdByTeacherId"] = exam.created_by_teacher_id
        data["referenceAnswer"] = exam.reference_answer_text or ""
    return data


def _exam_sub_to_dict(sub: ExamSubmission, *, for_student: bool = False) -> dict:
    stu = sub.student
    data = {
        "id": sub.id,
        "examId": sub.exam_id,
        "studentId": sub.student_id,
        "studentName": stu.name if stu else "",
        "roll": stu.roll if stu else "",
        "branch": stu.branch if stu else "",
        "division": stu.division if stu else "",
        "status": sub.status,
        "answerPdf": file_to_metadata(sub.answer_file),
        "extractionMethod": sub.extraction_method,
        "resultPublished": bool(sub.result_published),
        "submittedAt": sub.submitted_at.isoformat() if sub.submitted_at else None,
    }
    if not for_student or sub.result_published:
        data["score"] = sub.final_score
        data["percentage"] = sub.final_percentage
        data["grade"] = sub.final_grade
        data["teacherFeedback"] = sub.teacher_feedback
        data["activeDifficulty"] = sub.active_difficulty
        data["evaluationId"] = sub.evaluation_id
    if not for_student:
        data["evaluationResults"] = sub.evaluation_results or {}
        data["approved"] = bool(sub.approved)
    return data


@router.get("/{exam_type}")
def get_exam(exam_type: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    et = _validate_type(exam_type)
    if user.role == "teacher":
        exam = (
            db.query(ExamRecord)
            .filter(ExamRecord.exam_type == et, ExamRecord.created_by_teacher_id == user.id)
            .order_by(ExamRecord.updated_at.desc())
            .first()
        )
        if not exam:
            return {"exam": None, "submissions": []}
        subs = db.query(ExamSubmission).filter(ExamSubmission.exam_id == exam.id).all()
        return {"exam": _exam_to_dict(exam, for_student=False), "submissions": [_exam_sub_to_dict(s, for_student=False) for s in subs]}

    exam = (
        db.query(ExamRecord)
        .filter(ExamRecord.exam_type == et, ExamRecord.branch == user.branch, ExamRecord.division == user.division)
        .order_by(ExamRecord.updated_at.desc())
        .first()
    )
    if not exam:
        return {"exam": None, "submission": None}
    sub = db.query(ExamSubmission).filter(ExamSubmission.exam_id == exam.id, ExamSubmission.student_id == user.id).first()
    return {"exam": _exam_to_dict(exam, for_student=True), "submission": _exam_sub_to_dict(sub, for_student=True) if sub else None}


@router.put("/{exam_type}")
def upsert_exam(
    exam_type: str,
    payload: ExamUpsertRequest,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    et = _validate_type(exam_type)
    exam = (
        db.query(ExamRecord)
        .filter(ExamRecord.exam_type == et, ExamRecord.created_by_teacher_id == teacher.id)
        .first()
    )
    if exam:
        exam.title = payload.title.strip()
        exam.subject_name = payload.subjectName.strip()
        exam.course_code = payload.courseCode.strip()
        exam.branch = payload.branch.strip()
        exam.division = payload.division.strip()
        exam.total_marks = payload.totalMarks
        exam.exam_date = payload.examDate
        exam.rubric = payload.rubric
        exam.reference_answer_text = payload.referenceAnswer
        exam.metadata_json = payload.metadata
    else:
        exam = ExamRecord(
            id=f"{et}-{uuid.uuid4().hex[:10]}",
            exam_type=et,
            created_by_teacher_id=teacher.id,
            title=payload.title.strip(),
            subject_name=payload.subjectName.strip(),
            course_code=payload.courseCode.strip(),
            branch=payload.branch.strip(),
            division=payload.division.strip(),
            total_marks=payload.totalMarks,
            exam_date=payload.examDate,
            rubric=payload.rubric,
            reference_answer_text=payload.referenceAnswer,
            metadata_json=payload.metadata,
        )
        db.add(exam)
    db.commit()
    db.refresh(exam)
    event_bus.publish(f"exam.{et}.updated", {"examId": exam.id})
    return {"exam": _exam_to_dict(exam, for_student=False)}


@router.post("/{exam_type}/submissions/upload", status_code=status.HTTP_201_CREATED)
async def upload_exam_submission(
    exam_type: str,
    studentId: str = Form(...),
    file: UploadFile = File(...),
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    et = _validate_type(exam_type)
    exam = db.query(ExamRecord).filter(ExamRecord.exam_type == et, ExamRecord.created_by_teacher_id == teacher.id).first()
    if not exam:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Exam not configured yet.")

    stored = await save_uploaded_pdf(
        file,
        purpose="exam_submission",
        uploader=teacher,
        db=db,
        owner_teacher_id=teacher.id,
        owner_student_id=studentId,
        extract_text=True,
    )
    sub_id = f"{et}-sub-{exam.id}-{studentId}"
    sub = db.query(ExamSubmission).filter(ExamSubmission.id == sub_id).first()
    if sub:
        sub.answer_file_id = stored.id
        sub.extracted_text = stored.extracted_text
        sub.extraction_method = stored.extraction_method
        sub.status = "Submitted"
    else:
        sub = ExamSubmission(
            id=sub_id,
            exam_id=exam.id,
            student_id=studentId,
            answer_file_id=stored.id,
            extracted_text=stored.extracted_text,
            extraction_method=stored.extraction_method,
            status="Submitted",
        )
        db.add(sub)
    db.commit()
    db.refresh(sub)
    event_bus.publish(f"exam.{et}.submission", {"examId": exam.id, "submissionId": sub.id})
    return {"submission": _exam_sub_to_dict(sub, for_student=False)}


@router.post("/{exam_type}/submissions/{submission_id}/evaluate")
def evaluate_exam_submission(
    exam_type: str,
    submission_id: str,
    payload: EvaluateRequest,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    et = _validate_type(exam_type)
    sub = db.query(ExamSubmission).filter(ExamSubmission.id == submission_id).first()
    if not sub or not sub.exam or sub.exam.created_by_teacher_id != teacher.id or sub.exam.exam_type != et:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Exam submission not found.")

    exam = sub.exam
    res = evaluate_submission_content(
        title=exam.title,
        subject=exam.subject_name,
        student_text=sub.extracted_text or "",
        reference_text=exam.reference_answer_text or "",
        rubric=exam.rubric or [],
        total_marks=exam.total_marks,
        difficulty=payload.difficulty,
    )
    cache = dict(sub.evaluation_results or {})
    cache[res["difficulty"]] = res
    sub.evaluation_results = cache
    sub.active_difficulty = res["difficulty"]
    sub.evaluation_id = sub.evaluation_id or f"eval-{et}-{uuid.uuid4().hex[:10]}"
    sub.final_score = res["score"]
    sub.final_percentage = res["percentage"]
    sub.final_grade = res["grade"]
    sub.teacher_feedback = res["overallFeedback"]
    sub.status = "Evaluated"
    db.commit()
    db.refresh(sub)
    event_bus.publish(f"exam.{et}.evaluated", {"examId": exam.id, "submissionId": sub.id})
    return {"submission": _exam_sub_to_dict(sub, for_student=False)}


@router.post("/{exam_type}/publish-results")
def publish_exam_results(
    exam_type: str,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    et = _validate_type(exam_type)
    exam = db.query(ExamRecord).filter(ExamRecord.exam_type == et, ExamRecord.created_by_teacher_id == teacher.id).first()
    if not exam:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Exam not found.")

    exam.results_published = True
    exam.published_at = datetime.now(timezone.utc)
    subs = db.query(ExamSubmission).filter(ExamSubmission.exam_id == exam.id).all()
    count = 0
    for s in subs:
        if s.final_score is not None:
            s.approved = True
            s.result_published = True
            s.status = "Result Published"
            count += 1
            notif_id = f"notif-exam-{et}-{exam.id}-{s.student_id}"
            if not db.query(Notification).filter(Notification.id == notif_id).first():
                db.add(
                    Notification(
                        id=notif_id,
                        user_id=s.student_id,
                        exam_type=et,
                        kind="exam_result",
                        title=f"{'In-Sem' if et == 'insem' else 'End-Sem'} Result Published",
                        message=f"{exam.subject_name}: {s.final_score}/{exam.total_marks} (Grade {s.final_grade})",
                        target_path=f"/student/{et}",
                    )
                )
    db.commit()
    event_bus.publish(f"exam.{et}.published", {"examId": exam.id, "count": count})
    return {"exam": _exam_to_dict(exam, for_student=False), "publishedCount": count}

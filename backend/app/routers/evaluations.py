import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..database import get_db
from ..events import event_bus
from ..models import Assessment, Notification, Submission, User
from ..schemas import EvaluateRequest, TeacherReviewRequest, submission_to_dict
from ..security import require_teacher
from ..services.evaluator import calculate_grade, evaluate_submission_content
from ..services.pdf_ocr import extract_text_from_pdf_path
from ..storage import resolve_stored_path

router = APIRouter(prefix="/api/evaluations", tags=["evaluations"])


def _get_owned_submission(submission_id: str, teacher: User, db: Session) -> Submission:
    sub = db.query(Submission).filter(Submission.id == submission_id).first()
    if not sub:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Submission not found.")
    if not sub.assessment or sub.assessment.created_by_teacher_id != teacher.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You do not own this assessment.")
    return sub


def _ensure_submission_text(sub: Submission, db: Session) -> str:
    if sub.extracted_text and sub.extracted_text.strip():
        return sub.extracted_text
    if sub.answer_file:
        path = resolve_stored_path(sub.answer_file.stored_filename)
        if path.exists():
            res = extract_text_from_pdf_path(path)
            sub.extracted_text = res["text"]
            sub.extraction_method = res["method"]
            sub.extraction_warning = res["warning"]
            sub.answer_file.extracted_text = res["text"]
            sub.answer_file.extraction_method = res["method"]
            sub.answer_file.extraction_pages = res["pages"]
            sub.answer_file.extraction_warning = res["warning"]
            db.flush()
            return res["text"]
    return ""


@router.post("/{submission_id}/evaluate")
def evaluate_submission(
    submission_id: str,
    payload: EvaluateRequest,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    sub = _get_owned_submission(submission_id, teacher, db)
    asg = sub.assessment
    diff = (payload.difficulty or "moderate").strip().lower()
    if diff not in ("easy", "moderate", "hard"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Difficulty must be easy, moderate, or hard.")

    existing_cache = dict(sub.evaluation_results or {})
    if diff in existing_cache and not payload.force:
        eval_result = existing_cache[diff]
    else:
        student_text = _ensure_submission_text(sub, db)
        ref_text = (asg.reference_answer_text or "").strip()
        if not ref_text and asg.reference_answer_file and asg.reference_answer_file.extracted_text:
            ref_text = asg.reference_answer_file.extracted_text

        eval_result = evaluate_submission_content(
            title=asg.title,
            subject=asg.subject_name,
            student_text=student_text,
            reference_text=ref_text,
            rubric=asg.rubric or [],
            total_marks=asg.total_marks,
            difficulty=diff,
        )
        existing_cache[diff] = eval_result

    sub.evaluation_results = existing_cache
    sub.active_difficulty = diff
    if not sub.evaluation_id:
        sub.evaluation_id = f"eval-{uuid.uuid4().hex[:12]}"
    sub.final_score = float(eval_result["score"])
    sub.final_percentage = float(eval_result["percentage"])
    sub.final_grade = str(eval_result["grade"])
    if not sub.teacher_feedback:
        sub.teacher_feedback = eval_result.get("overallFeedback")
    if sub.status in ("Submitted", "Under Evaluation", "Pending"):
        sub.status = "Evaluated"

    db.commit()
    db.refresh(sub)

    event_bus.publish(
        "evaluation.completed",
        {"assessmentId": asg.id, "submissionId": sub.id, "difficulty": diff, "engine": eval_result.get("engine")},
    )
    return {"submission": submission_to_dict(sub, for_student=False), "evaluation": eval_result}


@router.patch("/{submission_id}/review")
def save_teacher_review(
    submission_id: str,
    payload: TeacherReviewRequest,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    sub = _get_owned_submission(submission_id, teacher, db)
    asg = sub.assessment
    diff = (payload.difficulty or sub.active_difficulty or "moderate").strip().lower()
    cache = dict(sub.evaluation_results or {})
    current = dict(cache.get(diff) or {
        "difficulty": diff,
        "engine": "teacher-manual",
        "totalMarks": asg.total_marks,
        "questionWiseResults": [],
    })

    if payload.questionWiseResults is not None:
        current["questionWiseResults"] = payload.questionWiseResults
        if payload.finalScore is None:
            recomputed = sum(float(q.get("awardedMarks") or 0) for q in payload.questionWiseResults)
            payload.finalScore = round(max(0.0, min(float(asg.total_marks), recomputed)), 2)

    if payload.finalScore is not None:
        score = round(max(0.0, min(float(asg.total_marks), float(payload.finalScore))), 2)
        pct = round((score / asg.total_marks) * 100, 2) if asg.total_marks > 0 else 0.0
        grade = calculate_grade(pct)
        current["score"] = score
        current["percentage"] = pct
        current["grade"] = grade
        sub.final_score = score
        sub.final_percentage = pct
        sub.final_grade = grade

    if payload.teacherFeedback is not None:
        current["overallFeedback"] = payload.teacherFeedback
        sub.teacher_feedback = payload.teacherFeedback

    current["teacherReviewed"] = True
    cache[diff] = current
    sub.evaluation_results = cache
    sub.active_difficulty = diff
    sub.teacher_reviewed = True

    if payload.approve:
        sub.approved = True
        sub.approved_by = teacher.name
        sub.approved_at = datetime.now(timezone.utc)
        if not sub.result_published:
            sub.status = "Approved"

    db.commit()
    db.refresh(sub)

    event_bus.publish("evaluation.reviewed", {"assessmentId": asg.id, "submissionId": sub.id})
    return {"submission": submission_to_dict(sub, for_student=False)}


@router.post("/{submission_id}/approve")
def approve_evaluation(
    submission_id: str,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    sub = _get_owned_submission(submission_id, teacher, db)
    sub.approved = True
    sub.approved_by = teacher.name
    sub.approved_at = datetime.now(timezone.utc)
    if not sub.result_published:
        sub.status = "Approved"
    db.commit()
    db.refresh(sub)
    event_bus.publish("evaluation.approved", {"assessmentId": sub.assessment_id, "submissionId": sub.id})
    return {"submission": submission_to_dict(sub, for_student=False)}


@router.post("/assessments/{assessment_id}/publish-results")
def publish_assessment_results(
    assessment_id: str,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    asg = db.query(Assessment).filter(Assessment.id == assessment_id).first()
    if not asg:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assessment not found.")
    if asg.created_by_teacher_id != teacher.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You do not own this assessment.")

    now = datetime.now(timezone.utc)
    asg.results_published = True
    asg.results_published_at = now

    subs = db.query(Submission).filter(Submission.assessment_id == asg.id).all()
    published_count = 0
    for sub in subs:
        if sub.final_score is not None or sub.is_late:
            sub.approved = True
            sub.approved_by = sub.approved_by or teacher.name
            sub.approved_at = sub.approved_at or now
            sub.result_published = True
            sub.result_published_at = now
            sub.status = "Result Published" if not sub.is_late else "Late / Failed"
            published_count += 1

            notif_id = f"notif-result-{asg.id}-{sub.student_id}"
            if not db.query(Notification).filter(Notification.id == notif_id).first():
                db.add(
                    Notification(
                        id=notif_id,
                        user_id=sub.student_id,
                        assessment_id=asg.id,
                        kind="result_published",
                        title=f"Result Published: {asg.title}",
                        message=f"Score: {sub.final_score}/{asg.total_marks} (Grade {sub.final_grade or 'F'})",
                        target_path=f"/student/results/{asg.id}",
                        is_read=False,
                    )
                )

    db.commit()
    event_bus.publish(
        "results.published",
        {"assessmentId": asg.id, "publishedCount": published_count},
    )
    return {"assessmentId": asg.id, "resultsPublished": True, "publishedCount": published_count}


@router.get("/by-eval/{evaluation_id}")
def get_by_evaluation_id(
    evaluation_id: str,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    sub = db.query(Submission).filter(Submission.evaluation_id == evaluation_id).first()
    if not sub:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evaluation not found.")
    if not sub.assessment or sub.assessment.created_by_teacher_id != teacher.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You do not own this evaluation.")
    return {"submission": submission_to_dict(sub, for_student=False)}

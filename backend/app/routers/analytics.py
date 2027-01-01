import csv
import io
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Assessment, Submission, User
from ..security import require_teacher

router = APIRouter(prefix="/api", tags=["analytics-reports"])


def _owned_assessment(assessment_id: str, teacher: User, db: Session) -> Assessment:
    asg = db.query(Assessment).filter(Assessment.id == assessment_id).first()
    if not asg:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assessment not found.")
    if asg.created_by_teacher_id != teacher.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You do not own this assessment.")
    return asg


@router.get("/analytics")
def get_analytics(
    assessmentId: Optional[str] = None,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    assessments = (
        db.query(Assessment)
        .filter(Assessment.created_by_teacher_id == teacher.id)
        .order_by(Assessment.created_at.desc())
        .all()
    )
    if not assessments:
        return {
            "assessments": [],
            "selectedAssessmentId": None,
            "kpis": {
                "totalStudents": 0,
                "submittedCount": 0,
                "evaluatedCount": 0,
                "submissionRate": 0,
                "classAverage": 0,
                "highestScore": 0,
                "lowestScore": 0,
                "passRate": 0,
            },
            "scoreDistribution": [],
            "rubricBreakdown": [],
        }

    selected = _owned_assessment(assessmentId, teacher, db) if assessmentId else assessments[0]
    eligible_count = (
        db.query(User)
        .filter(User.role == "student", User.branch == selected.branch, User.division == selected.division)
        .count()
    )
    subs = db.query(Submission).filter(Submission.assessment_id == selected.id).all()
    evaluated = [s for s in subs if s.final_score is not None]
    scores = [float(s.final_score) for s in evaluated]
    percentages = [float(s.final_percentage or 0) for s in evaluated]

    buckets = [
        {"name": "0–39%", "students": 0},
        {"name": "40–59%", "students": 0},
        {"name": "60–74%", "students": 0},
        {"name": "75–89%", "students": 0},
        {"name": "90–100%", "students": 0},
    ]
    for pct in percentages:
        if pct < 40:
            buckets[0]["students"] += 1
        elif pct < 60:
            buckets[1]["students"] += 1
        elif pct < 75:
            buckets[2]["students"] += 1
        elif pct < 90:
            buckets[3]["students"] += 1
        else:
            buckets[4]["students"] += 1

    rubric_totals: dict[str, dict[str, float]] = {}
    for s in evaluated:
        active = (s.evaluation_results or {}).get(s.active_difficulty) or {}
        for q in active.get("questionWiseResults") or []:
            cname = str(q.get("criterionName") or q.get("question") or "Criterion")
            max_m = float(q.get("maxMarks") or 0)
            award = float(q.get("awardedMarks") or 0)
            entry = rubric_totals.setdefault(cname, {"sum": 0.0, "max": max_m, "count": 0.0})
            entry["sum"] += award
            entry["count"] += 1
            if max_m > entry["max"]:
                entry["max"] = max_m

    rubric_breakdown = [
        {
            "name": name,
            "average": round(v["sum"] / v["count"], 2) if v["count"] else 0,
            "maxMarks": v["max"],
            "percentage": round(((v["sum"] / v["count"]) / v["max"]) * 100, 1) if v["count"] and v["max"] else 0,
        }
        for name, v in rubric_totals.items()
    ]

    passed = sum(1 for pct in percentages if pct >= 40)
    return {
        "assessments": [{"id": a.id, "title": a.title, "courseCode": a.course_code, "totalMarks": a.total_marks} for a in assessments],
        "selectedAssessmentId": selected.id,
        "totalMarks": selected.total_marks,
        "kpis": {
            "totalStudents": eligible_count,
            "submittedCount": len(subs),
            "evaluatedCount": len(evaluated),
            "submissionRate": round((len(subs) / eligible_count) * 100, 1) if eligible_count else 0,
            "classAverage": round(sum(scores) / len(scores), 2) if scores else 0,
            "highestScore": max(scores) if scores else 0,
            "lowestScore": min(scores) if scores else 0,
            "passRate": round((passed / len(evaluated)) * 100, 1) if evaluated else 0,
        },
        "scoreDistribution": buckets,
        "rubricBreakdown": rubric_breakdown,
    }


@router.get("/reports/gradesheet/{assessment_id}")
def get_gradesheet(
    assessment_id: str,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    asg = _owned_assessment(assessment_id, teacher, db)
    students = (
        db.query(User)
        .filter(User.role == "student", User.branch == asg.branch, User.division == asg.division)
        .order_by(User.roll.asc())
        .all()
    )
    subs_by_student = {
        s.student_id: s
        for s in db.query(Submission).filter(Submission.assessment_id == asg.id).all()
    }

    rows = []
    for stu in students:
        sub = subs_by_student.get(stu.id)
        rows.append(
            {
                "studentId": stu.id,
                "roll": stu.roll,
                "name": stu.name,
                "branch": stu.branch,
                "division": stu.division,
                "status": sub.status if sub else "Pending",
                "totalMarks": asg.total_marks,
                "score": sub.final_score if sub else None,
                "percentage": sub.final_percentage if sub else None,
                "grade": sub.final_grade if sub else None,
                "submittedAt": sub.submitted_at.isoformat() if sub and sub.submitted_at else None,
                "evaluationEngine": ((sub.evaluation_results or {}).get(sub.active_difficulty) or {}).get("engine") if sub else None,
            }
        )
    return {
        "assessment": {
            "id": asg.id,
            "title": asg.title,
            "subjectName": asg.subject_name,
            "courseCode": asg.course_code,
            "branch": asg.branch,
            "division": asg.division,
            "totalMarks": asg.total_marks,
        },
        "rows": rows,
    }


@router.get("/reports/gradesheet/{assessment_id}/csv")
def export_gradesheet_csv(
    assessment_id: str,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    sheet = get_gradesheet(assessment_id, teacher, db)
    asg = sheet["assessment"]

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Roll Number", "Student Name", "Branch", "Division", "Status", "Total Marks", "Awarded Score", "Percentage", "Grade", "Submitted At", "Evaluation Engine"])
    for r in sheet["rows"]:
        writer.writerow([
            r["roll"], r["name"], r["branch"], r["division"], r["status"],
            r["totalMarks"], r["score"] if r["score"] is not None else "",
            r["percentage"] if r["percentage"] is not None else "",
            r["grade"] or "", r["submittedAt"] or "", r["evaluationEngine"] or "",
        ])

    buf.seek(0)
    safe_name = f"GradeSheet_{asg['courseCode']}_{asg['title']}".replace(" ", "_")
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{safe_name}.csv"'},
    )

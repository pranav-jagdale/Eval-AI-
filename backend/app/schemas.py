from typing import Any, Optional
from pydantic import BaseModel, Field


class LoginTeacherRequest(BaseModel):
    email: str
    password: str


class RegisterTeacherRequest(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    email: str
    password: str = Field(min_length=6, max_length=128)
    department: str = "Electronics & Telecommunication"
    institution: str = "EvalAI Engineering Institute"


class LoginStudentRequest(BaseModel):
    roll: str
    password: str


class RegisterStudentRequest(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    roll: str = Field(min_length=2, max_length=64)
    password: str = Field(min_length=6, max_length=128)
    branch: str = "ENTC"
    division: str = "TE ENTC – A"
    email: Optional[str] = None


class RubricCriterion(BaseModel):
    id: Optional[Any] = None
    name: str
    description: str = ""
    marks: float = Field(gt=0)


class FileMetadata(BaseModel):
    id: str
    name: str
    size: int
    type: str = "application/pdf"
    url: str
    uploadedAt: str
    extractionMethod: Optional[str] = None
    extractionPages: Optional[int] = None
    extractionWarning: Optional[str] = None


class AssessmentCreateRequest(BaseModel):
    assessmentCategory: str = "assignment"
    title: str
    subjectName: str
    courseCode: str
    branch: str
    division: str
    academicYear: str = "2026–27"
    assignmentType: str = "Written Assignment"
    totalMarks: int = Field(gt=0)
    dueDate: str
    dueTime: str = "23:59"
    description: str = ""
    rubric: list[dict[str, Any]] = Field(default_factory=list)
    aiEnabled: bool = True
    features: dict[str, Any] = Field(default_factory=dict)
    referenceAnswer: Optional[str] = None
    questionPaperFileId: Optional[str] = None
    referenceAnswerFileId: Optional[str] = None
    publish: bool = False


class AssessmentUpdateRequest(BaseModel):
    title: Optional[str] = None
    subjectName: Optional[str] = None
    courseCode: Optional[str] = None
    branch: Optional[str] = None
    division: Optional[str] = None
    academicYear: Optional[str] = None
    assignmentType: Optional[str] = None
    totalMarks: Optional[int] = None
    dueDate: Optional[str] = None
    dueTime: Optional[str] = None
    description: Optional[str] = None
    rubric: Optional[list[dict[str, Any]]] = None
    referenceAnswer: Optional[str] = None
    questionPaperFileId: Optional[str] = None
    referenceAnswerFileId: Optional[str] = None
    aiEnabled: Optional[bool] = None
    features: Optional[dict[str, Any]] = None


class EvaluateRequest(BaseModel):
    difficulty: str = "moderate"
    force: bool = False


class TeacherReviewRequest(BaseModel):
    difficulty: Optional[str] = None
    finalScore: Optional[float] = None
    teacherFeedback: Optional[str] = None
    questionWiseResults: Optional[list[dict[str, Any]]] = None
    approve: bool = False


class ExamUpsertRequest(BaseModel):
    title: str
    subjectName: str
    courseCode: str
    branch: str = "ENTC"
    division: str = "TE ENTC – A"
    totalMarks: int = Field(gt=0)
    examDate: Optional[str] = None
    rubric: list[dict[str, Any]] = Field(default_factory=list)
    referenceAnswer: Optional[str] = None
    questionPaperFileId: Optional[str] = None
    referenceAnswerFileId: Optional[str] = None
    metadata: dict[str, Any] = Field(default_factory=dict)


def file_to_metadata(file_obj) -> Optional[dict]:
    if not file_obj:
        return None
    return {
        "id": file_obj.id,
        "name": file_obj.original_name,
        "size": file_obj.size_bytes,
        "type": file_obj.mime_type,
        "url": f"/api/files/{file_obj.id}",
        "uploadedAt": file_obj.created_at.isoformat() if file_obj.created_at else "",
        "extractionMethod": file_obj.extraction_method,
        "extractionPages": file_obj.extraction_pages,
        "extractionWarning": file_obj.extraction_warning,
    }


def user_to_public(user) -> dict:
    base = {
        "id": user.id,
        "role": user.role,
        "name": user.name,
        "email": user.email,
        "branch": user.branch,
        "division": user.division,
    }
    if user.role == "teacher":
        base["teacherId"] = user.id
        base["department"] = user.department
        base["institution"] = user.institution
    else:
        base["studentId"] = user.id
        base["roll"] = user.roll
    return base


def assessment_to_teacher_dict(a) -> dict:
    return {
        "id": a.id,
        "assignmentId": a.id,
        "createdByTeacherId": a.created_by_teacher_id,
        "assessmentCategory": a.assessment_category,
        "title": a.title,
        "subjectName": a.subject_name,
        "subject": a.subject_name,
        "courseCode": a.course_code,
        "course": f"{a.subject_name} ({a.course_code})",
        "branch": a.branch,
        "division": a.division,
        "academicYear": a.academic_year,
        "assignmentType": a.assignment_type,
        "totalMarks": a.total_marks,
        "dueDate": a.due_date,
        "dueTime": a.due_time,
        "description": a.description,
        "rubric": a.rubric or [],
        "questions": a.rubric or [],
        "aiEnabled": a.ai_enabled,
        "features": a.features or {},
        "referenceAnswer": a.reference_answer_text or "",
        "questionPaperPdf": file_to_metadata(a.question_paper_file),
        "referenceAnswerPdf": file_to_metadata(a.reference_answer_file),
        "status": a.status,
        "publishedAt": a.published_at.isoformat() if a.published_at else None,
        "resultsPublished": bool(a.results_published),
        "resultsPublishedAt": a.results_published_at.isoformat() if a.results_published_at else None,
        "createdAt": a.created_at.isoformat() if a.created_at else None,
        "updatedAt": a.updated_at.isoformat() if a.updated_at else None,
    }


def assessment_to_student_dict(a) -> dict:
    """Strictly omits referenceAnswer and referenceAnswerPdf for student safety."""
    return {
        "id": a.id,
        "assignmentId": a.id,
        "assessmentCategory": a.assessment_category,
        "title": a.title,
        "subjectName": a.subject_name,
        "subject": a.subject_name,
        "courseCode": a.course_code,
        "course": f"{a.subject_name} ({a.course_code})",
        "branch": a.branch,
        "division": a.division,
        "academicYear": a.academic_year,
        "assignmentType": a.assignment_type,
        "totalMarks": a.total_marks,
        "dueDate": a.due_date,
        "dueTime": a.due_time,
        "description": a.description,
        "rubric": [
            {"id": r.get("id"), "name": r.get("name"), "description": r.get("description", ""), "marks": r.get("marks")}
            for r in (a.rubric or [])
        ],
        "status": a.status,
        "publishedAt": a.published_at.isoformat() if a.published_at else None,
        "resultsPublished": bool(a.results_published),
        "questionPaperPdf": file_to_metadata(a.question_paper_file),
        "createdAt": a.created_at.isoformat() if a.created_at else None,
    }


def submission_to_dict(s, *, include_evaluation: bool = True, for_student: bool = False) -> dict:
    a = s.assessment
    stu = s.student
    total_marks = a.total_marks if a else 20
    data = {
        "id": s.id,
        "submissionId": s.id,
        "assignmentId": s.assessment_id,
        "assessmentTitle": a.title if a else "",
        "subjectName": a.subject_name if a else "",
        "courseCode": a.course_code if a else "",
        "totalMarks": total_marks,
        "studentId": s.student_id,
        "studentName": stu.name if stu else "",
        "studentRoll": stu.roll if stu else "",
        "roll": stu.roll if stu else "",
        "branch": stu.branch if stu else "",
        "division": stu.division if stu else "",
        "status": s.status,
        "isLate": bool(s.is_late),
        "submittedAt": s.submitted_at.isoformat() if s.submitted_at else None,
        "updatedAt": s.updated_at.isoformat() if s.updated_at else None,
        "answerPdf": file_to_metadata(s.answer_file),
        "extractionMethod": s.extraction_method,
        "extractionWarning": s.extraction_warning,
        "resultPublished": bool(s.result_published),
        "resultPublishedAt": s.result_published_at.isoformat() if s.result_published_at else None,
        "approved": bool(s.approved),
        "approvedBy": s.approved_by,
        "approvedAt": s.approved_at.isoformat() if s.approved_at else None,
    }
    if not for_student:
        data["extractedText"] = s.extracted_text or ""
        data["activeDifficulty"] = s.active_difficulty
        data["evaluationId"] = s.evaluation_id
        data["evaluationResults"] = s.evaluation_results or {}
        data["score"] = s.final_score
        data["percentage"] = s.final_percentage
        data["grade"] = s.final_grade
        data["teacherFeedback"] = s.teacher_feedback
        data["teacherReviewed"] = bool(s.teacher_reviewed)
    elif include_evaluation and s.result_published:
        active_eval = (s.evaluation_results or {}).get(s.active_difficulty) or {}
        data["evaluationId"] = s.evaluation_id
        data["activeDifficulty"] = s.active_difficulty
        data["score"] = s.final_score
        data["percentage"] = s.final_percentage
        data["grade"] = s.final_grade
        data["teacherFeedback"] = s.teacher_feedback or active_eval.get("overallFeedback") or ""
        data["questionWiseResults"] = active_eval.get("questionWiseResults") or []
        data["evaluationEngine"] = active_eval.get("engine")
        data["evaluationModel"] = active_eval.get("model")
    else:
        data["score"] = None
        data["percentage"] = None
        data["grade"] = None
        data["teacherFeedback"] = None
        data["questionWiseResults"] = []
    return data

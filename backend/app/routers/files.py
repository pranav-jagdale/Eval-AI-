from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Assessment, ExamRecord, StoredFile, Submission, User
from ..schemas import file_to_metadata
from ..security import get_current_user
from ..storage import resolve_stored_path, save_uploaded_pdf

router = APIRouter(prefix="/api/files", tags=["files"])

ALLOWED_PURPOSES = {
    "question_paper",
    "reference_answer",
    "student_submission",
    "exam_paper",
    "exam_reference",
    "exam_submission",
}


@router.post("/upload", status_code=status.HTTP_201_CREATED)
async def upload_pdf(
    file: UploadFile = File(...),
    purpose: str = Form("question_paper"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if purpose not in ALLOWED_PURPOSES:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid upload purpose.")

    if purpose in ("question_paper", "reference_answer", "exam_paper", "exam_reference", "exam_submission"):
        if user.role != "teacher":
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only teachers can upload this document type.")
        record = await save_uploaded_pdf(
            file,
            purpose=purpose,
            uploader=user,
            db=db,
            owner_teacher_id=user.id,
            extract_text=True,
        )
    else:
        if user.role not in ("student", "teacher"):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden.")
        record = await save_uploaded_pdf(
            file,
            purpose=purpose,
            uploader=user,
            db=db,
            owner_teacher_id=user.id if user.role == "teacher" else None,
            owner_student_id=user.id if user.role == "student" else None,
            extract_text=True,
        )

    db.commit()
    db.refresh(record)
    meta = file_to_metadata(record)
    meta["extractedTextPreview"] = (record.extracted_text or "")[:500]
    return {"file": meta}


def _authorize_file_access(record: StoredFile, user: User, db: Session) -> None:
    if record.uploaded_by_user_id == user.id:
        return

    # Reference answers are STRICTLY teacher-only (and only the owning teacher).
    if record.purpose in ("reference_answer", "exam_reference"):
        if user.role == "teacher" and record.owner_teacher_id == user.id:
            return
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access to reference answer files is forbidden.")

    if user.role == "teacher":
        if record.owner_teacher_id == user.id:
            return
        # Allow owning teacher to read student submissions for their own assessments.
        sub = db.query(Submission).filter(Submission.answer_file_id == record.id).first()
        if sub and sub.assessment and sub.assessment.created_by_teacher_id == user.id:
            return
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You do not have access to this file.")

    # Student access rules
    if record.owner_student_id == user.id:
        return
    if record.purpose == "question_paper":
        asg = db.query(Assessment).filter(
            Assessment.question_paper_file_id == record.id,
            Assessment.status == "Published",
        ).first()
        if asg and asg.branch == user.branch and asg.division == user.division:
            return
    if record.purpose == "exam_paper":
        exam = db.query(ExamRecord).filter(ExamRecord.question_paper_file_id == record.id).first()
        if exam and exam.branch == user.branch and exam.division == user.division:
            return
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You do not have access to this file.")


@router.get("/{file_id}")
def download_pdf(
    file_id: str,
    download: bool = False,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    record = db.query(StoredFile).filter(StoredFile.id == file_id).first()
    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found.")
    _authorize_file_access(record, user, db)

    path = resolve_stored_path(record.stored_filename)
    if not path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Stored file binary is missing.")

    disposition = "attachment" if download else "inline"
    return FileResponse(
        path=str(path),
        media_type=record.mime_type or "application/pdf",
        filename=record.original_name,
        headers={"Content-Disposition": f'{disposition}; filename="{record.original_name}"'},
    )


@router.get("/{file_id}/meta")
def get_file_meta(
    file_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    record = db.query(StoredFile).filter(StoredFile.id == file_id).first()
    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found.")
    _authorize_file_access(record, user, db)
    meta = file_to_metadata(record)
    if user.role == "teacher":
        meta["extractedText"] = record.extracted_text or ""
    return {"file": meta}

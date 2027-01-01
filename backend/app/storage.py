import hashlib
import os
import re
import uuid
from pathlib import Path
from typing import Optional

from fastapi import HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from .config import settings
from .models import StoredFile, User

PDF_MAGIC = b"%PDF-"


def sanitize_display_name(name: str) -> str:
    base = os.path.basename((name or "document.pdf").replace("\\", "/"))
    cleaned = re.sub(r"[^\w.\- ()]", "_", base).strip()
    return cleaned or "document.pdf"


def resolve_stored_path(stored_filename: str) -> Path:
    safe_name = os.path.basename(stored_filename)
    full_path = (settings.UPLOAD_DIR / safe_name).resolve()
    if settings.UPLOAD_DIR.resolve() not in full_path.parents:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid file path.")
    return full_path


async def save_uploaded_pdf(
    upload: UploadFile,
    *,
    purpose: str,
    uploader: User,
    db: Session,
    owner_teacher_id: Optional[str] = None,
    owner_student_id: Optional[str] = None,
    extract_text: bool = True,
) -> StoredFile:
    content = await upload.read()
    if not content:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded PDF file is empty.")
    if len(content) > settings.MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"PDF exceeds maximum allowed size of {settings.MAX_UPLOAD_MB} MB.",
        )

    original_name = sanitize_display_name(upload.filename or "document.pdf")
    is_pdf_ext = original_name.lower().endswith(".pdf")
    is_pdf_mime = (upload.content_type or "").lower() in ("application/pdf", "application/x-pdf", "application/octet-stream")
    if not (content.startswith(PDF_MAGIC) or (is_pdf_ext and is_pdf_mime and b"%PDF" in content[:1024])):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only valid PDF files are accepted.",
        )

    file_id = f"file-{uuid.uuid4().hex}"
    stored_filename = f"{file_id}.pdf"
    target_path = resolve_stored_path(stored_filename)
    target_path.write_bytes(content)

    sha256 = hashlib.sha256(content).hexdigest()

    extracted_text = None
    extraction_method = None
    extraction_pages = None
    extraction_warning = None

    if extract_text:
        from .services.pdf_ocr import extract_text_from_pdf_path

        extraction = extract_text_from_pdf_path(target_path)
        extracted_text = extraction["text"]
        extraction_method = extraction["method"]
        extraction_pages = extraction["pages"]
        extraction_warning = extraction["warning"]

    record = StoredFile(
        id=file_id,
        original_name=original_name,
        stored_filename=stored_filename,
        mime_type="application/pdf",
        size_bytes=len(content),
        sha256=sha256,
        purpose=purpose,
        uploaded_by_user_id=uploader.id,
        owner_teacher_id=owner_teacher_id,
        owner_student_id=owner_student_id,
        extracted_text=extracted_text,
        extraction_method=extraction_method,
        extraction_pages=extraction_pages,
        extraction_warning=extraction_warning,
    )
    db.add(record)
    db.flush()
    return record


def save_raw_pdf_bytes(
    content: bytes,
    *,
    original_name: str,
    purpose: str,
    uploader: User,
    db: Session,
    owner_teacher_id: Optional[str] = None,
    owner_student_id: Optional[str] = None,
    extract_text: bool = True,
) -> StoredFile:
    if not content:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="PDF data is empty.")
    if len(content) > settings.MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"PDF exceeds maximum allowed size of {settings.MAX_UPLOAD_MB} MB.",
        )

    file_id = f"file-{uuid.uuid4().hex}"
    stored_filename = f"{file_id}.pdf"
    target_path = resolve_stored_path(stored_filename)
    target_path.write_bytes(content)

    extracted_text = None
    extraction_method = None
    extraction_pages = None
    extraction_warning = None

    if extract_text:
        from .services.pdf_ocr import extract_text_from_pdf_path

        extraction = extract_text_from_pdf_path(target_path)
        extracted_text = extraction["text"]
        extraction_method = extraction["method"]
        extraction_pages = extraction["pages"]
        extraction_warning = extraction["warning"]

    record = StoredFile(
        id=file_id,
        original_name=sanitize_display_name(original_name),
        stored_filename=stored_filename,
        mime_type="application/pdf",
        size_bytes=len(content),
        sha256=hashlib.sha256(content).hexdigest(),
        purpose=purpose,
        uploaded_by_user_id=uploader.id,
        owner_teacher_id=owner_teacher_id,
        owner_student_id=owner_student_id,
        extracted_text=extracted_text,
        extraction_method=extraction_method,
        extraction_pages=extraction_pages,
        extraction_warning=extraction_warning,
    )
    db.add(record)
    db.flush()
    return record


def storage_usage_summary() -> dict:
    total_bytes = 0
    file_count = 0
    if settings.UPLOAD_DIR.exists():
        for item in settings.UPLOAD_DIR.iterdir():
            if item.is_file():
                file_count += 1
                try:
                    total_bytes += item.stat().st_size
                except OSError:
                    pass
    return {
        "upload_dir": str(settings.UPLOAD_DIR),
        "file_count": file_count,
        "total_bytes": total_bytes,
        "total_mb": round(total_bytes / (1024 * 1024), 3),
        "max_upload_mb": settings.MAX_UPLOAD_MB,
    }

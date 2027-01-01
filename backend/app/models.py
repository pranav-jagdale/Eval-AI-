from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from .database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(String(100), primary_key=True)
    role = Column(String(20), nullable=False, index=True)  # "teacher" | "student"
    email = Column(String(255), unique=True, nullable=True, index=True)
    roll = Column(String(64), unique=True, nullable=True, index=True)
    roll_normalized = Column(String(64), unique=True, nullable=True, index=True)
    name = Column(String(255), nullable=False)
    department = Column(String(255), nullable=True)
    institution = Column(String(255), nullable=True)
    branch = Column(String(100), nullable=True, index=True)
    division = Column(String(100), nullable=True, index=True)
    password_hash = Column(String(512), nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class StoredFile(Base):
    __tablename__ = "stored_files"

    id = Column(String(100), primary_key=True)
    original_name = Column(String(500), nullable=False)
    stored_filename = Column(String(255), unique=True, nullable=False)
    mime_type = Column(String(120), nullable=False, default="application/pdf")
    size_bytes = Column(Integer, nullable=False)
    sha256 = Column(String(64), nullable=False, index=True)
    purpose = Column(String(50), nullable=False)  # question_paper | reference_answer | student_submission | exam_paper | exam_reference | exam_submission
    uploaded_by_user_id = Column(String(100), ForeignKey("users.id"), nullable=False)
    owner_teacher_id = Column(String(100), nullable=True, index=True)
    owner_student_id = Column(String(100), nullable=True, index=True)
    extracted_text = Column(Text, nullable=True)
    extraction_method = Column(String(50), nullable=True)  # text-layer | ocr | hybrid | empty | unavailable
    extraction_pages = Column(Integer, nullable=True)
    extraction_warning = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class Assessment(Base):
    __tablename__ = "assessments"

    id = Column(String(100), primary_key=True)
    created_by_teacher_id = Column(String(100), ForeignKey("users.id"), nullable=False, index=True)
    assessment_category = Column(String(40), nullable=False, default="assignment")  # assignment | in-sem | end-sem
    title = Column(String(300), nullable=False)
    subject_name = Column(String(200), nullable=False)
    course_code = Column(String(60), nullable=False)
    branch = Column(String(100), nullable=False, index=True)
    division = Column(String(100), nullable=False, index=True)
    academic_year = Column(String(40), nullable=False, default="2026–27")
    assignment_type = Column(String(100), nullable=False, default="Written Assignment")
    total_marks = Column(Integer, nullable=False, default=20)
    due_date = Column(String(30), nullable=False)
    due_time = Column(String(20), nullable=False, default="23:59")
    description = Column(Text, nullable=False, default="")
    rubric = Column(JSON, nullable=False, default=list)
    ai_enabled = Column(Boolean, default=True, nullable=False)
    features = Column(JSON, nullable=False, default=dict)

    # Protected server-side reference answer (NEVER serialized to students)
    reference_answer_text = Column(Text, nullable=True)
    question_paper_file_id = Column(String(100), ForeignKey("stored_files.id"), nullable=True)
    reference_answer_file_id = Column(String(100), ForeignKey("stored_files.id"), nullable=True)

    status = Column(String(40), nullable=False, default="Draft")  # Draft | Published
    published_at = Column(DateTime(timezone=True), nullable=True)
    results_published = Column(Boolean, default=False, nullable=False)
    results_published_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    question_paper_file = relationship("StoredFile", foreign_keys=[question_paper_file_id])
    reference_answer_file = relationship("StoredFile", foreign_keys=[reference_answer_file_id])
    submissions = relationship("Submission", back_populates="assessment", cascade="all, delete-orphan")


class Submission(Base):
    __tablename__ = "submissions"
    __table_args__ = (
        UniqueConstraint("assessment_id", "student_id", name="uq_submission_assessment_student"),
    )

    id = Column(String(160), primary_key=True)
    assessment_id = Column(String(100), ForeignKey("assessments.id", ondelete="CASCADE"), nullable=False, index=True)
    student_id = Column(String(100), ForeignKey("users.id"), nullable=False, index=True)
    answer_file_id = Column(String(100), ForeignKey("stored_files.id"), nullable=True)
    extracted_text = Column(Text, nullable=True)
    extraction_method = Column(String(50), nullable=True)
    extraction_warning = Column(Text, nullable=True)
    status = Column(String(50), nullable=False, default="Submitted")  # Submitted | Under Evaluation | Evaluated | Approved | Result Published | Late / Failed
    is_late = Column(Boolean, default=False, nullable=False)
    submitted_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    # Isolated multi-difficulty evaluation cache: {"easy": {...}, "moderate": {...}, "hard": {...}}
    evaluation_results = Column(JSON, nullable=False, default=dict)
    active_difficulty = Column(String(20), nullable=False, default="moderate")
    evaluation_id = Column(String(160), nullable=True, index=True)
    final_score = Column(Float, nullable=True)
    final_percentage = Column(Float, nullable=True)
    final_grade = Column(String(10), nullable=True)
    teacher_feedback = Column(Text, nullable=True)
    teacher_reviewed = Column(Boolean, default=False, nullable=False)
    approved = Column(Boolean, default=False, nullable=False)
    approved_by = Column(String(255), nullable=True)
    approved_at = Column(DateTime(timezone=True), nullable=True)
    result_published = Column(Boolean, default=False, nullable=False)
    result_published_at = Column(DateTime(timezone=True), nullable=True)

    assessment = relationship("Assessment", back_populates="submissions")
    student = relationship("User", foreign_keys=[student_id])
    answer_file = relationship("StoredFile", foreign_keys=[answer_file_id])


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(String(200), primary_key=True)
    user_id = Column(String(100), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    assessment_id = Column(String(100), ForeignKey("assessments.id", ondelete="CASCADE"), nullable=True, index=True)
    exam_type = Column(String(20), nullable=True)  # "insem" | "endsem" | None
    kind = Column(String(50), nullable=False, default="assignment_published")  # assignment_published | result_published | exam_published | exam_result
    title = Column(String(300), nullable=False)
    message = Column(Text, nullable=False, default="")
    target_path = Column(String(300), nullable=True)
    due_date = Column(String(30), nullable=True)
    due_time = Column(String(20), nullable=True)
    is_read = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class ExamRecord(Base):
    """Persistent storage for In-Sem and End-Sem examinations."""
    __tablename__ = "exams"

    id = Column(String(100), primary_key=True)
    exam_type = Column(String(20), nullable=False, index=True)  # "insem" | "endsem"
    created_by_teacher_id = Column(String(100), ForeignKey("users.id"), nullable=False, index=True)
    title = Column(String(300), nullable=False)
    subject_name = Column(String(200), nullable=False)
    course_code = Column(String(60), nullable=False)
    branch = Column(String(100), nullable=False, default="ENTC")
    division = Column(String(100), nullable=False, default="TE ENTC – A")
    total_marks = Column(Integer, nullable=False, default=30)
    exam_date = Column(String(30), nullable=True)
    rubric = Column(JSON, nullable=False, default=list)
    reference_answer_text = Column(Text, nullable=True)
    question_paper_file_id = Column(String(100), ForeignKey("stored_files.id"), nullable=True)
    reference_answer_file_id = Column(String(100), ForeignKey("stored_files.id"), nullable=True)
    status = Column(String(40), nullable=False, default="Active")
    results_published = Column(Boolean, default=False, nullable=False)
    published_at = Column(DateTime(timezone=True), nullable=True)
    metadata_json = Column(JSON, nullable=False, default=dict)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    submissions = relationship("ExamSubmission", back_populates="exam", cascade="all, delete-orphan")


class ExamSubmission(Base):
    __tablename__ = "exam_submissions"
    __table_args__ = (
        UniqueConstraint("exam_id", "student_id", name="uq_exam_submission_student"),
    )

    id = Column(String(160), primary_key=True)
    exam_id = Column(String(100), ForeignKey("exams.id", ondelete="CASCADE"), nullable=False, index=True)
    student_id = Column(String(100), ForeignKey("users.id"), nullable=False, index=True)
    answer_file_id = Column(String(100), ForeignKey("stored_files.id"), nullable=True)
    extracted_text = Column(Text, nullable=True)
    extraction_method = Column(String(50), nullable=True)
    status = Column(String(50), nullable=False, default="Submitted")
    evaluation_results = Column(JSON, nullable=False, default=dict)
    active_difficulty = Column(String(20), nullable=False, default="moderate")
    evaluation_id = Column(String(160), nullable=True, index=True)
    final_score = Column(Float, nullable=True)
    final_percentage = Column(Float, nullable=True)
    final_grade = Column(String(10), nullable=True)
    teacher_feedback = Column(Text, nullable=True)
    approved = Column(Boolean, default=False, nullable=False)
    result_published = Column(Boolean, default=False, nullable=False)
    submitted_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    exam = relationship("ExamRecord", back_populates="submissions")
    student = relationship("User", foreign_keys=[student_id])
    answer_file = relationship("StoredFile", foreign_keys=[answer_file_id])

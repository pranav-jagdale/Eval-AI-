import re
import uuid

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import User
from ..schemas import (
    LoginStudentRequest,
    LoginTeacherRequest,
    RegisterStudentRequest,
    RegisterTeacherRequest,
    user_to_public,
)
from ..security import (
    create_access_token,
    get_current_user,
    hash_password,
    normalize_roll,
    require_teacher,
    verify_password,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/teacher/login")
def teacher_login(payload: LoginTeacherRequest, response: Response, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    user = db.query(User).filter(User.role == "teacher", User.email == email).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid teacher email or password.",
        )
    token, expires_in = create_access_token(user)
    response.set_cookie(
        key="evalai_token",
        value=token,
        httponly=True,
        samesite="lax",
        max_age=expires_in,
    )
    return {
        "accessToken": token,
        "tokenType": "bearer",
        "expiresIn": expires_in,
        "user": user_to_public(user),
    }


@router.post("/teacher/register", status_code=status.HTTP_201_CREATED)
def teacher_register(payload: RegisterTeacherRequest, response: Response, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    if not re.match(r"^[^\s@]+@[^\s@]+\.[^\s@]+$", email):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Please enter a valid email address.")
    existing = db.query(User).filter(User.email == email).first()
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An account with this email already exists.")

    user = User(
        id=f"teacher-{uuid.uuid4().hex[:10]}",
        role="teacher",
        email=email,
        name=payload.name.strip(),
        department=payload.department.strip(),
        institution=payload.institution.strip(),
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token, expires_in = create_access_token(user)
    response.set_cookie(key="evalai_token", value=token, httponly=True, samesite="lax", max_age=expires_in)
    return {
        "accessToken": token,
        "tokenType": "bearer",
        "expiresIn": expires_in,
        "user": user_to_public(user),
    }


@router.post("/student/login")
def student_login(payload: LoginStudentRequest, response: Response, db: Session = Depends(get_db)):
    roll_norm = normalize_roll(payload.roll)
    user = db.query(User).filter(User.role == "student", User.roll_normalized == roll_norm).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid roll number or password.",
        )
    token, expires_in = create_access_token(user)
    response.set_cookie(key="evalai_token", value=token, httponly=True, samesite="lax", max_age=expires_in)
    return {
        "accessToken": token,
        "tokenType": "bearer",
        "expiresIn": expires_in,
        "user": user_to_public(user),
    }


@router.post("/student/register", status_code=status.HTTP_201_CREATED)
def student_register(payload: RegisterStudentRequest, response: Response, db: Session = Depends(get_db)):
    roll_clean = payload.roll.strip().upper()
    roll_norm = normalize_roll(roll_clean)
    if not roll_norm:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Please enter a valid roll number.")
    existing = db.query(User).filter(User.roll_normalized == roll_norm).first()
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="A student with this roll number already exists.")

    email = payload.email.strip().lower() if payload.email else None
    if email and db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An account with this email already exists.")

    user = User(
        id=f"stu-{uuid.uuid4().hex[:10]}",
        role="student",
        roll=roll_clean,
        roll_normalized=roll_norm,
        email=email,
        name=payload.name.strip(),
        branch=payload.branch.strip(),
        division=payload.division.strip(),
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token, expires_in = create_access_token(user)
    response.set_cookie(key="evalai_token", value=token, httponly=True, samesite="lax", max_age=expires_in)
    return {
        "accessToken": token,
        "tokenType": "bearer",
        "expiresIn": expires_in,
        "user": user_to_public(user),
    }


@router.post("/logout")
def logout(response: Response):
    response.delete_cookie("evalai_token")
    return {"status": "ok"}


@router.get("/me")
def get_me(user: User = Depends(get_current_user)):
    return {"user": user_to_public(user)}


@router.get("/students")
def list_students(
    branch: str | None = None,
    division: str | None = None,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    query = db.query(User).filter(User.role == "student", User.is_active.is_(True))
    if branch:
        query = query.filter(User.branch == branch)
    if division:
        query = query.filter(User.division == division)
    rows = query.order_by(User.roll.asc()).all()
    return {"students": [user_to_public(u) for u in rows]}

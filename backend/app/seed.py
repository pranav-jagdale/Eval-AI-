from sqlalchemy.orm import Session

from .config import settings
from .models import User
from .security import hash_password, normalize_roll

DEMO_TEACHERS = [
    {
        "id": "teacher-123",
        "email": "teacher@college.edu",
        "name": "Prof. Meera Deshpande",
        "department": "Electronics & Telecommunication",
        "institution": "EvalAI Engineering Institute",
        "password": "teacher123",
    },
    {
        "id": "teacher-B-456",
        "email": "teacherb@college.edu",
        "name": "Prof. Rajesh Kulkarni",
        "department": "Computer Engineering",
        "institution": "EvalAI Engineering Institute",
        "password": "teacher123",
    },
]

DEMO_STUDENTS = [
    {"id": "stu-rahul", "name": "Rahul Patil", "roll": "ET202-041", "branch": "ENTC", "division": "TE ENTC – A"},
    {"id": "stu-sneha", "name": "Sneha Kulkarni", "roll": "ET202-089", "branch": "ENTC", "division": "TE ENTC – A"},
    {"id": "stu-aarav", "name": "Aarav Sharma", "roll": "ET202-012", "branch": "ENTC", "division": "TE ENTC – A"},
    {"id": "stu-priya", "name": "Priya Deshmukh", "roll": "ET202-056", "branch": "ENTC", "division": "TE ENTC – A"},
    {"id": "stu-rohan", "name": "Rohan Jadhav", "roll": "ET202-102", "branch": "ENTC", "division": "TE ENTC – A"},
    {"id": "stu-ananya", "name": "Ananya Kulkarni", "roll": "ET202-077", "branch": "ENTC", "division": "TE ENTC – A"},
    {"id": "stu-aditya", "name": "Aditya Shinde", "roll": "ET202-034", "branch": "ENTC", "division": "TE ENTC – A"},
    {"id": "stu-vikram", "name": "Vikram Joshi", "roll": "ET202-095", "branch": "ENTC", "division": "TE ENTC – A"},
    # Student in a different division to verify targeting isolation
    {"id": "stu-cs-divb", "name": "Neha Verma", "roll": "CS202-015", "branch": "CS", "division": "TE CS – B"},
]


def seed_demo_users(db: Session) -> None:
    if not settings.SEED_DEMO_ACCOUNTS:
        return

    changed = False
    for t in DEMO_TEACHERS:
        existing = db.query(User).filter((User.id == t["id"]) | (User.email == t["email"])).first()
        if not existing:
            db.add(
                User(
                    id=t["id"],
                    role="teacher",
                    email=t["email"],
                    name=t["name"],
                    department=t["department"],
                    institution=t["institution"],
                    password_hash=hash_password(t["password"]),
                )
            )
            changed = True

    for s in DEMO_STUDENTS:
        roll_norm = normalize_roll(s["roll"])
        existing = db.query(User).filter((User.id == s["id"]) | (User.roll_normalized == roll_norm)).first()
        if not existing:
            db.add(
                User(
                    id=s["id"],
                    role="student",
                    roll=s["roll"],
                    roll_normalized=roll_norm,
                    name=s["name"],
                    branch=s["branch"],
                    division=s["division"],
                    password_hash=hash_password("student123"),
                )
            )
            changed = True

    if changed:
        db.commit()

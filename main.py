import os
import logging
import secrets
import uuid
from fastapi import FastAPI, Depends, HTTPException, Query, Request, UploadFile
from starlette.middleware.sessions import SessionMiddleware
from sqlalchemy import func
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.exc import IntegrityError
from database import SessionLocal, migrate_database
import models
from security import hash_password, normalize_email, verify_password
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

app = FastAPI()
migrate_database()

session_secret = os.getenv("SESSION_SECRET")
if not session_secret:
    session_secret = secrets.token_urlsafe(32)
    logging.warning(
        "SESSION_SECRET is unset; sessions will be invalidated when the server restarts"
    )
app.add_middleware(
    SessionMiddleware,
    secret_key=session_secret,
    max_age=12 * 60 * 60,
    same_site="lax",
    https_only=os.getenv("COOKIE_SECURE", "").lower() == "true",
)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


class UserCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=8, max_length=128)

    @field_validator("name")
    @classmethod
    def trim_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Name cannot be blank")
        return value

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        return normalize_email(value)


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        return normalize_email(value)


def user_response(user: models.User) -> dict:
    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "role": user.role,
    }


def get_current_user(
    request: Request, db: Session = Depends(get_db)
) -> models.User:
    user_id = request.session.get("user_id")
    if not isinstance(user_id, int):
        raise HTTPException(status_code=401, detail="Authentication required")
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if user is None:
        request.session.clear()
        raise HTTPException(status_code=401, detail="Authentication required")
    if user.role not in {"student", "teacher"}:
        request.session.clear()
        raise HTTPException(status_code=403, detail="Invalid account role")
    return user


def require_teacher(
    user: models.User = Depends(get_current_user),
) -> models.User:
    if user.role != "teacher":
        raise HTTPException(status_code=403, detail="Teacher access required")
    return user


def require_student(
    user: models.User = Depends(get_current_user),
) -> models.User:
    if user.role != "student":
        raise HTTPException(status_code=403, detail="Student access required")
    return user


@app.post("/auth/register", status_code=201)
def register_student(user: UserCreate, request: Request, db: Session = Depends(get_db)):
    new_user = models.User(
        name=user.name,
        email=user.email,
        password_hash=hash_password(user.password),
        role="student",
    )
    db.add(new_user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Email is already registered")
    db.refresh(new_user)
    request.session["user_id"] = new_user.id
    return user_response(new_user)


@app.post("/auth/login")
def login(credentials: LoginRequest, request: Request, db: Session = Depends(get_db)):
    user = (
        db.query(models.User)
        .filter(models.User.email == credentials.email)
        .first()
    )
    if user is None or not verify_password(credentials.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    request.session["user_id"] = user.id
    return user_response(user)


@app.post("/auth/logout")
def logout(request: Request):
    request.session.clear()
    return {"message": "Logged out"}


@app.get("/auth/me")
def current_user(user: models.User = Depends(get_current_user)):
    return user_response(user)


class CourseCreate(BaseModel):
    name: str
    code: str

@app.get("/courses", dependencies=[Depends(get_current_user)])
def list_courses(db: Session = Depends(get_db)):
    return db.query(models.Course).all()


@app.get("/")
def home():
    return {"message": "Hello, lab tracker!"}


@app.post("/courses", dependencies=[Depends(require_teacher)])
def create_course(
    course: CourseCreate,
    db: Session = Depends(get_db),
):
    new_course = models.Course(name=course.name, code=course.code)
    db.add(new_course)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=400, detail="course code already exists")
    db.refresh(new_course)
    return new_course



class LabCreate(BaseModel):
    title: str
    deadline: str
    course_id: int


@app.post("/labs", dependencies=[Depends(require_teacher)])
def create_lab(
    lab: LabCreate,
    db: Session = Depends(get_db),
):
    new_lab = models.Lab(title=lab.title, deadline=lab.deadline, course_id=lab.course_id)
    db.add(new_lab)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=400, detail="course_id does not exist")
    db.refresh(new_lab)
    return new_lab


@app.get("/labs", dependencies=[Depends(get_current_user)])
def list_labs(db: Session = Depends(get_db)):
    return db.query(models.Lab).all()




class SubmissionCreate(BaseModel):
    lab_id: int
    file_or_link: str


class SubmissionGrade(BaseModel):
    grade: int = Field(ge=0, le=5, strict=True)
    feedback: str


@app.post("/submissions")
def create_submission(
    sub: SubmissionCreate,
    db: Session = Depends(get_db),
    user: models.User = Depends(require_student),
):
    new_sub = models.Submission(
        lab_id=sub.lab_id,
        student_id=user.id,
        student_name=user.name,
        file_or_link=sub.file_or_link,
    )
    db.add(new_sub)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=400, detail="lab_id does not exist")
    db.refresh(new_sub)
    return new_sub


@app.get("/submissions")
def list_submissions(
    user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    submissions = db.query(models.Submission)
    if user.role == "student":
        submissions = submissions.filter(models.Submission.student_id == user.id)
    elif user.role != "teacher":
        raise HTTPException(status_code=403, detail="Invalid account role")
    return submissions.all()


@app.get("/teacher/submissions", dependencies=[Depends(require_teacher)])
def list_teacher_submissions(
    course_id: int | None = Query(default=None, ge=1),
    lab_id: int | None = Query(default=None, ge=1),
    status: str = Query(default="all", pattern="^(all|submitted|graded)$"),
    student: str | None = Query(default=None, max_length=100),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    db: Session = Depends(get_db),
):
    submissions = db.query(models.Submission).join(
        models.Lab,
        models.Submission.lab_id == models.Lab.id,
    )
    if course_id is not None:
        submissions = submissions.filter(models.Lab.course_id == course_id)
    if lab_id is not None:
        submissions = submissions.filter(models.Submission.lab_id == lab_id)
    if status == "submitted":
        submissions = submissions.filter(models.Submission.grade.is_(None))
    elif status == "graded":
        submissions = submissions.filter(models.Submission.grade.is_not(None))
    if student and student.strip():
        submissions = submissions.filter(
            models.Submission.student_name.ilike(f"%{student.strip()}%")
        )

    total = submissions.count()
    ungraded_count = submissions.filter(models.Submission.grade.is_(None)).count()
    graded_count = submissions.filter(models.Submission.grade.is_not(None)).count()
    total_pages = max(1, (total + page_size - 1) // page_size)
    page = min(page, total_pages)
    items = (
        submissions.order_by(models.Submission.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    pending_total = (
        db.query(func.count(models.Submission.id))
        .filter(models.Submission.grade.is_(None))
        .scalar()
    )

    return {
        "items": items,
        "total": total,
        "ungraded_count": ungraded_count,
        "graded_count": graded_count,
        "pending_total": pending_total or 0,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
    }


@app.patch(
    "/submissions/{submission_id}/grade",
    dependencies=[Depends(require_teacher)],
)
def grade_submission(
    submission_id: int,
    grading: SubmissionGrade,
    db: Session = Depends(get_db),
):
    sub = db.query(models.Submission).filter(models.Submission.id == submission_id).first()
    if not sub:
        raise HTTPException(status_code=404, detail="Submission not found")
    sub.grade = grading.grade
    sub.grade_scale = 5
    sub.feedback = grading.feedback
    sub.status = "graded"
    db.commit()
    db.refresh(sub)
    return sub


UPLOAD_DIR = "uploads"
ALLOWED = {".pdf", ".docx", ".txt", ".zip", ".py", ".png", ".jpg"}
os.makedirs(UPLOAD_DIR, exist_ok=True)


@app.post("/upload")
def upload_file(
    file: UploadFile,
    user: models.User = Depends(require_student),
    db: Session = Depends(get_db),
):
    name = os.path.basename(file.filename or "")
    if os.path.splitext(name)[1].lower() not in ALLOWED:
        raise HTTPException(status_code=400, detail="File type not allowed")
    data = file.file.read(10 * 1024 * 1024 + 1)
    if len(data) > 10 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File is larger than 10 MB")
    saved = f"{uuid.uuid4().hex[:8]}_{name}"
    with open(os.path.join(UPLOAD_DIR, saved), "wb") as out:
        out.write(data)
    db.add(models.Upload(filename=saved, owner_id=user.id))
    db.commit()
    return {"url": f"/uploads/{saved}"}


@app.get("/uploads/{filename}")
def download_upload(
    filename: str,
    user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if os.path.basename(filename) != filename:
        raise HTTPException(status_code=404, detail="File not found")
    path = os.path.join(UPLOAD_DIR, filename)
    if not os.path.isfile(path):
        raise HTTPException(status_code=404, detail="File not found")
    if user.role == "student":
        owned_file = (
            db.query(models.Upload)
            .filter(
                models.Upload.filename == filename,
                models.Upload.owner_id == user.id,
            )
            .first()
        )
        if owned_file is None:
            raise HTTPException(status_code=404, detail="File not found")
    elif user.role != "teacher":
        raise HTTPException(status_code=403, detail="Invalid account role")
    return FileResponse(path)


app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/app")
def serve_frontend(request: Request):
    request.session.clear()
    return FileResponse("static/index.html", headers={"Cache-Control": "no-store"})



@app.get("/teacher")
def teacher_page():
    return FileResponse("static/teacher.html", headers={"Cache-Control": "no-store"})


@app.get("/student")
def student_page():
    return FileResponse("static/student.html", headers={"Cache-Control": "no-store"})
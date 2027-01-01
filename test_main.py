"""
Automated tests for the Course Lab Submission Tracker API.

Run with:  pytest
"""

import uuid

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.orm import sessionmaker

from main import app, get_db
from database import Base
from models import User
from security import hash_password

# --- Use a separate database just for tests, so real data is never touched ---
TEST_DATABASE_URL = "sqlite:///./test.db"
engine = create_engine(TEST_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(bind=engine)


@event.listens_for(engine, "connect")
def enable_foreign_keys(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


# Start every test run with empty tables
Base.metadata.drop_all(bind=engine)
Base.metadata.create_all(bind=engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


# Tell FastAPI: whenever a route asks for get_db, use our test version instead
app.dependency_overrides[get_db] = override_get_db

client = TestClient(app)


def login_as_teacher():
    email = f"teacher-{uuid.uuid4().hex}@example.com"
    db = TestingSessionLocal()
    db.add(
        User(
            name="Teacher",
            email=email,
            password_hash=hash_password("teacher-password"),
            role="teacher",
        )
    )
    db.commit()
    db.close()
    response = client.post(
        "/auth/login",
        json={"email": email, "password": "teacher-password"},
    )
    assert response.status_code == 200
    return response.json()


def register_student(name="Achraf"):
    email = f"student-{uuid.uuid4().hex}@example.com"
    response = client.post(
        "/auth/register",
        json={"name": name, "email": email, "password": "student-password"},
    )
    assert response.status_code == 201
    return response.json()


def test_create_course():
    login_as_teacher()
    response = client.post("/courses", json={"name": "Databases", "code": "DB101"})
    assert response.status_code == 200
    data = response.json()
    assert data["code"] == "DB101"
    assert "id" in data


def test_duplicate_course_code_is_rejected():
    login_as_teacher()
    client.post("/courses", json={"name": "Networks", "code": "NET101"})
    response = client.post("/courses", json={"name": "Again", "code": "NET101"})
    assert response.status_code == 400


def test_list_courses():
    login_as_teacher()
    response = client.get("/courses")
    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_create_lab_with_valid_course():
    login_as_teacher()
    course = client.post("/courses", json={"name": "Web Dev", "code": "WD101"}).json()
    response = client.post("/labs", json={
        "title": "Lab 1: Setup",
        "deadline": "2026-08-01",
        "course_id": course["id"],
    })
    assert response.status_code == 200
    assert response.json()["title"] == "Lab 1: Setup"


def test_create_lab_with_invalid_course_is_rejected():
    login_as_teacher()
    response = client.post("/labs", json={
        "title": "Ghost Lab",
        "deadline": "2026-08-01",
        "course_id": 999999,
    })
    assert response.status_code == 400
    assert response.json()["detail"] == "course_id does not exist"


def test_create_submission_and_grade_it():
    login_as_teacher()
    course = client.post("/courses", json={"name": "AI", "code": "AI101"}).json()
    lab = client.post("/labs", json={
        "title": "Lab X",
        "deadline": "2026-08-05",
        "course_id": course["id"],
    }).json()

    register_student()
    submission = client.post("/submissions", json={
        "lab_id": lab["id"],
        "file_or_link": "https://github.com/achraf/lab-x",
    }).json()
    assert submission["status"] == "submitted"
    assert submission["grade"] is None

    login_as_teacher()
    graded = client.patch(f"/submissions/{submission['id']}/grade", json={
        "grade": 5,
        "feedback": "Good job",
    })
    assert graded.status_code == 200
    graded_data = graded.json()
    assert graded_data["grade"] == 5
    assert graded_data["grade_scale"] == 5
    assert graded_data["status"] == "graded"


def test_zero_grade_is_valid():
    login_as_teacher()
    course = client.post("/courses", json={"name": "Basics", "code": "BA101"}).json()
    lab = client.post("/labs", json={
        "title": "Fundamentals",
        "deadline": "2026-08-05",
        "course_id": course["id"],
    }).json()
    register_student()
    submission = client.post("/submissions", json={
        "lab_id": lab["id"],
        "file_or_link": "https://example.com/work",
    }).json()
    login_as_teacher()
    response = client.patch(f"/submissions/{submission['id']}/grade", json={
        "grade": 0,
        "feedback": "Please improve",
    })
    assert response.status_code == 200
    assert response.json()["grade"] == 0
    assert response.json()["grade_scale"] == 5


def test_grading_nonexistent_submission_returns_404():
    login_as_teacher()
    response = client.patch("/submissions/999999/grade", json={
        "grade": 5,
        "feedback": "N/A",
    })
    assert response.status_code == 404


def test_grade_above_5_is_rejected():
    login_as_teacher()
    response = client.patch("/submissions/1/grade", json={"grade": 6, "feedback": "x"})
    assert response.status_code == 422


def test_negative_grade_is_rejected():
    login_as_teacher()
    response = client.patch("/submissions/1/grade", json={"grade": -1, "feedback": "x"})
    assert response.status_code == 422


def test_fractional_grade_is_rejected():
    login_as_teacher()
    response = client.patch("/submissions/1/grade", json={"grade": 3.5, "feedback": "x"})
    assert response.status_code == 422


def test_upload_file():
    login_as_teacher()
    course = client.post("/courses", json={"name": "Uploads", "code": "UP101"}).json()
    lab = client.post("/labs", json={
        "title": "Upload lab",
        "deadline": "2026-08-01",
        "course_id": course["id"],
    }).json()
    register_student()
    ok = client.post("/upload", files={"file": ("lab.txt", b"hello")})
    assert ok.status_code == 200
    client.post(
        "/submissions",
        json={"lab_id": lab["id"], "file_or_link": ok.json()["url"]},
    )
    assert client.get(ok.json()["url"]).content == b"hello"
    upload_name = ok.json()["url"].rsplit("/", 1)[1]
    other_student = register_student("Other")
    assert client.get(f"/uploads/{upload_name}").status_code == 404
    assert other_student["role"] == "student"
    bad = client.post("/upload", files={"file": ("x.html", b"<b>")})
    assert bad.status_code == 400


def test_student_registration_does_not_grant_teacher_access():
    email = f"student-{uuid.uuid4().hex}@example.com"
    response = client.post(
        "/auth/register",
        json={
            "name": "Achraf",
            "email": email,
            "password": "student-password",
            "role": "teacher",
        },
    )
    assert response.status_code == 201
    user = response.json()
    assert user["role"] == "student"
    assert "password_hash" not in user
    response = client.post("/courses", json={"name": "Nope", "code": "NO101"})
    assert response.status_code == 403


def test_students_only_see_their_own_submissions():
    login_as_teacher()
    course = client.post("/courses", json={"name": "Privacy", "code": "PR101"}).json()
    lab = client.post("/labs", json={
        "title": "Private lab",
        "deadline": "2026-08-01",
        "course_id": course["id"],
    }).json()

    first_student = register_student("First")
    client.post(
        "/submissions",
        json={"lab_id": lab["id"], "file_or_link": "https://example.com/first"},
    )
    register_student("Second")
    assert client.get("/submissions").json() == []

    login_as_teacher()
    submissions = client.get("/submissions").json()
    first_student_submissions = [
        submission
        for submission in submissions
        if submission["student_id"] == first_student["id"]
    ]
    assert len(first_student_submissions) == 1


def test_teacher_submission_filters_and_paginates():
    login_as_teacher()
    first_course = client.post(
        "/courses",
        json={"name": "Filter A", "code": f"FA{uuid.uuid4().hex[:6]}"},
    ).json()
    second_course = client.post(
        "/courses",
        json={"name": "Filter B", "code": f"FB{uuid.uuid4().hex[:6]}"},
    ).json()
    first_lab = client.post("/labs", json={
        "title": "Lab A",
        "deadline": "2026-08-01",
        "course_id": first_course["id"],
    }).json()
    second_lab = client.post("/labs", json={
        "title": "Lab B",
        "deadline": "2026-08-01",
        "course_id": second_course["id"],
    }).json()

    register_student("Alice Example")
    first_alice_submission = client.post("/submissions", json={
        "lab_id": first_lab["id"],
        "file_or_link": "https://example.com/alice-first",
    }).json()
    second_alice_submission = client.post("/submissions", json={
        "lab_id": first_lab["id"],
        "file_or_link": "https://example.com/alice-second",
    }).json()
    register_student("Bob Example")
    bob_submission = client.post("/submissions", json={
        "lab_id": second_lab["id"],
        "file_or_link": "https://example.com/bob",
    }).json()

    login_as_teacher()
    graded = client.patch(
        f"/submissions/{bob_submission['id']}/grade",
        json={"grade": 4, "feedback": "Good"},
    )
    assert graded.status_code == 200

    first_page = client.get("/teacher/submissions", params={
        "course_id": first_course["id"],
        "status": "submitted",
        "student": "alice",
        "page": 1,
        "page_size": 1,
    })
    first_page_data = first_page.json()
    assert first_page.status_code == 200
    assert first_page_data["total"] == 2
    assert first_page_data["ungraded_count"] == 2
    assert first_page_data["pending_total"] >= 2
    assert first_page_data["total_pages"] == 2
    assert first_page_data["items"][0]["id"] == second_alice_submission["id"]

    second_page = client.get("/teacher/submissions", params={
        "course_id": first_course["id"],
        "status": "submitted",
        "student": "alice",
        "page": 2,
        "page_size": 1,
    }).json()
    assert second_page["items"][0]["id"] == first_alice_submission["id"]

    graded_result = client.get("/teacher/submissions", params={
        "course_id": second_course["id"],
        "status": "graded",
        "student": "BOB",
    }).json()
    assert graded_result["total"] == 1
    assert graded_result["items"][0]["id"] == bob_submission["id"]


def test_teacher_submission_list_requires_teacher():
    register_student()
    assert client.get("/teacher/submissions").status_code == 403


def test_legacy_submission_rows_survive_schema_migration():
    legacy_engine = create_engine("sqlite:///:memory:")
    with legacy_engine.begin() as connection:
        connection.execute(
            text(
                "CREATE TABLE submissions ("
                "id INTEGER PRIMARY KEY, student_name VARCHAR, "
                "lab_id INTEGER, file_or_link VARCHAR, status VARCHAR, "
                "grade INTEGER, feedback VARCHAR)"
            )
        )
        connection.execute(
            text(
                "INSERT INTO submissions "
                "(id, student_name, lab_id, file_or_link, status, grade) "
                "VALUES (1, 'Legacy student', 7, 'old-link', 'graded', 90)"
            )
        )

    from database import migrate_database

    migrate_database(legacy_engine)
    with legacy_engine.connect() as connection:
        columns = {column["name"] for column in inspect(connection).get_columns("submissions")}
        legacy_row = connection.execute(
            text(
                "SELECT student_name, student_id, grade, grade_scale "
                "FROM submissions WHERE id = 1"
            )
        ).one()
    legacy_engine.dispose()

    assert "student_id" in columns
    assert legacy_row == ("Legacy student", None, 90, 100)


def test_authentication_required_for_api_and_logout():
    register_student()
    assert client.get("/courses").status_code == 200
    assert client.post("/auth/logout").status_code == 200
    assert client.get("/courses").status_code == 401


def test_frontend_pages_are_not_cached():
    for path in ("/app", "/teacher", "/student"):
        response = client.get(path)
        assert response.headers["cache-control"] == "no-store"


def test_opening_landing_page_logs_out_user():
    register_student()
    assert client.get("/auth/me").status_code == 200

    response = client.get("/app")

    assert response.status_code == 200
    assert client.get("/auth/me").status_code == 401
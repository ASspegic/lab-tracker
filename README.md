# Course Lab Submission Tracker

Manufacturing Practice project (Summer 2026): a small web app that keeps lab
submissions, grades and feedback in one place, instead of spreadsheets, email
and chat messages.

## Features

- **Teacher dashboard** (`/teacher`): create courses and labs, see an overview
  of courses, labs, and submissions awaiting grading. Course and lab lists
  show the newest item first, with a control to expand them. They come
  before submissions; ungraded submissions appear newest first, separately
  from graded work, with search, course/lab/status filters, and pagination.
  Open submitted work, grade it on a 0–5 scale, and leave feedback. Scores of
  3–5 pass; scores of 0–2 fail (5 Excellent, 4 Good, 3 Acceptable).
- **Student portal** (`/student`): create an account, pick a lab, upload a file
  or paste a link, and track submission status, grades, and feedback.
- Responsive interface with clear status badges, accessible form labels, and
  separate entry points for teachers and students (`/app`).
- Signed session-cookie login with separate student and teacher permissions;
  returning to the main landing page (`/app`) signs out automatically.
- Uploads: PDF, DOCX, TXT, ZIP, PY, PNG, JPG, up to 10 MB.

## Tech stack

Python, FastAPI, SQLAlchemy, SQLite, HTML/CSS/JavaScript, Docker, pytest.

## Run it

```bash
git clone https://github.com/ASspegic/lab-tracker.git
cd lab-tracker
pip install -r requirements.txt
```

In PowerShell, generate and set the session secret before starting the app:

```powershell
$env:SESSION_SECRET = python -c "import secrets; print(secrets.token_urlsafe(32))"
uvicorn main:app --reload
```

Open http://127.0.0.1:8000/app for the landing page. Interactive API docs are
at `/docs`.
Set a stable `SESSION_SECRET` before starting the server so sessions survive
restarts. If it is unset, a temporary key is generated and a warning is logged.
For HTTPS deployments, also set `COOKIE_SECURE=true`.

Create the first teacher account from the project directory with
`python create_teacher.py`; it prompts for the name, email, and password.
Students can register at `/student`. Public registration always creates a
student account.
The database (`lab_tracker.db`) is created on first run. Existing submissions
remain visible to teachers, but are not assigned to student accounts.
Grades saved on the previous 0–100 scale are preserved as legacy grades; they
are not converted automatically and can be replaced with a new 0–5 grade.

### With Docker

```bash
docker build -t lab-tracker .
docker run -p 8000:8000 -e SESSION_SECRET="<generated-secret>" lab-tracker
```

Data and uploads stay inside the container and are lost if it is removed.
Mount persistent storage for the database and uploads before deploying.

## Tests

```bash
pip install pytest httpx
pytest
```

Tests use a separate database (`test.db`).

## API

| Method | Endpoint | Description |
|---|---|---|
| POST | `/auth/register` | Register as a student |
| POST | `/auth/login` | Sign in |
| POST | `/auth/logout` | Sign out |
| GET | `/auth/me` | Get the signed-in account |
| GET, POST | `/courses` | List or create courses |
| GET, POST | `/labs` | List or create labs |
| GET, POST | `/submissions` | List or create submissions |
| GET | `/teacher/submissions` | Teacher-only filtered and paginated submission list |
| PATCH | `/submissions/{id}/grade` | Set grade and feedback |
| POST | `/upload` | Upload a file, returns its address |

The teacher submission list accepts `course_id`, `lab_id`, `status`,
`student`, `page`, and `page_size` filters. Page size defaults to 10 and is
limited to 100.

Course/lab creation and grading require a teacher account. Submitting work and
uploading files require a student account. Students can only list and download
their own submissions/files; teachers can review all submissions.

## Project structure

```
main.py        API routes and pages
models.py      Course, Lab and Submission tables
database.py    Database connection and foreign key enforcement
security.py    Password hashing and email normalization
create_teacher.py  Interactive local teacher-account setup
test_main.py   Automated tests
static/        Teacher, student and start pages
uploads/       Uploaded files (created automatically)
```

## Limitations

- No editing or deleting from the interface.
- Deadlines are stored as text and not enforced.

## Future work

Delete and edit actions, deadline checks, online deployment.
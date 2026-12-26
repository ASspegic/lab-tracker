# Course Lab Submission Tracker

Manufacturing Practice project (Summer 2026): a small web app that keeps lab
submissions, grades and feedback in one place, instead of spreadsheets, email
and chat messages.

## Features

- **Teacher page** (`/teacher`): create courses and labs, open submitted work,
  grade it (0–100) and leave feedback.
- **Student page** (`/student`): pick a lab, upload a file or paste a link,
  and view status, grade and feedback by typing your name.
- Uploads: PDF, DOCX, TXT, ZIP, PY, PNG, JPG, up to 10 MB.

## Tech stack

Python, FastAPI, SQLAlchemy, SQLite, HTML/CSS/JavaScript, Docker, pytest.

## Run it

```bash
git clone https://github.com/ASspegic/lab-tracker.git
cd lab-tracker
pip install -r requirements.txt
uvicorn main:app --reload
```

Open http://127.0.0.1:8000/app. Interactive API docs are at `/docs`.
The database (`lab_tracker.db`) is created on first run.

### With Docker

```bash
docker build -t lab-tracker .
docker run -p 8000:8000 lab-tracker
```

Data and uploads stay inside the container and are lost if it is removed.

## Tests

```bash
pip install pytest httpx
pytest
```

Tests use a separate database (`test.db`). The upload test leaves a small file
in `uploads/`.

## API

| Method | Endpoint | Description |
|---|---|---|
| GET, POST | `/courses` | List or create courses |
| GET, POST | `/labs` | List or create labs |
| GET, POST | `/submissions` | List or create submissions |
| PATCH | `/submissions/{id}/grade` | Set grade and feedback |
| POST | `/upload` | Upload a file, returns its address |

## Project structure

```
main.py        API routes and pages
models.py      Course, Lab and Submission tables
database.py    Database connection and foreign key enforcement
test_main.py   Automated tests
static/        Teacher, student and start pages
uploads/       Uploaded files (created automatically)
```

## Limitations

- No login: anyone can open either page, see all submissions and files.
- No editing or deleting from the interface.
- Deadlines are stored as text and not enforced.

## Future work

Authentication and roles, delete and edit actions, deadline checks,
online deployment.
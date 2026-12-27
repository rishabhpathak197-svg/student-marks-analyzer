# Student Marks and Grade Analyzer

Streamlit + SQLite app for analyzing internal assessment marks and finding subjects that need improvement.

## Run it

On Windows, double-click `run.bat`. Or run the steps yourself:

```bash
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # macOS / Linux
pip install -r requirements.txt
python seed_demo.py            # optional: fictional sample data
streamlit run app.py
```

`marks.db` is created automatically. On first launch you create the faculty account;
run it for the first time on your own machine, before anyone else can reach it.
Sign in and Sign up are tabs on one page. Later sign-ups (student or faculty) work only after a faculty user approves them under User Accounts.

## Features

1. Add students and marks
2. Validate marks against maximum marks (in the app and by database constraints)
3. View individual student marks
4. Total, percentage and grade
5. Highest, lowest and average, with subjects flagged for improvement
6. Download a student's subject report as CSV (added on `feature/csv-report-export`)

## Login and roles

| Role | Can do |
|---|---|
| Faculty | Add, edit and delete marks; class analysis; approve sign-ups; create logins |
| Student | View only their own marks; change password |

Passwords are stored as salted PBKDF2-SHA256 hashes. Five wrong attempts lock the account for one minute.
Refreshing the browser signs you out. There is no password reset: ask for a new database or add one as a future feature.

## Database (`marks.db`)

- `students(student_id, usn, student_name, semester)`
- `marks(mark_id, student_id, subject_code, subject_name, assessment, marks_obtained, maximum_marks)`
- `signup_requests(...)`: sign-ups waiting for approval
- `users(user_id, username, password_hash, salt, role, student_id, failed_attempts, locked_until, created_at)`

## Grading scale

O >= 90, A+ >= 80, A >= 70, B+ >= 60, B >= 55, C >= 50, P >= 40, F below 40.
Edit `GRADE_BANDS` in `grades.py` to match your scheme.

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest
```

## How AI tools were used

Claude (Anthropic) generated the database schema, application code, tests and this README from the
assignment brief, then ran the tests and clicked through the app to check it.

## Screenshots (sample data)

![Sign up](screenshots/1_signup.png)

![Login](screenshots/2_login.png)

![Dashboard](screenshots/3_dashboard.png)

![Add student and marks](screenshots/4_add.png)

![Student report](screenshots/5_report.png)

![User accounts](screenshots/6_accounts.png)

![Student view (read-only)](screenshots/7_student_view.png)


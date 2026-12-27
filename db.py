"""SQLite schema and data access for marks.db."""
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

DB_PATH = Path(os.environ.get("MARKS_DB", Path(__file__).with_name("marks.db")))

SCHEMA = """
CREATE TABLE IF NOT EXISTS students (
    student_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    usn          TEXT    NOT NULL UNIQUE COLLATE NOCASE,
    student_name TEXT    NOT NULL,
    semester     INTEGER NOT NULL CHECK (semester BETWEEN 1 AND 8)
);
CREATE TABLE IF NOT EXISTS marks (
    mark_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id     INTEGER NOT NULL REFERENCES students(student_id) ON DELETE CASCADE,
    subject_code   TEXT    NOT NULL COLLATE NOCASE,
    subject_name   TEXT    NOT NULL,
    assessment     TEXT    NOT NULL,
    marks_obtained REAL    NOT NULL,
    maximum_marks  REAL    NOT NULL,
    CHECK (maximum_marks > 0),
    CHECK (marks_obtained >= 0 AND marks_obtained <= maximum_marks),
    UNIQUE (student_id, subject_code, assessment)
);
CREATE TABLE IF NOT EXISTS users (
    user_id         INTEGER PRIMARY KEY AUTOINCREMENT,
    username        TEXT    NOT NULL UNIQUE COLLATE NOCASE,
    password_hash   BLOB    NOT NULL,
    salt            BLOB    NOT NULL,
    role            TEXT    NOT NULL CHECK (role IN ('faculty', 'student')),
    student_id      INTEGER UNIQUE REFERENCES students(student_id) ON DELETE CASCADE,
    failed_attempts INTEGER NOT NULL DEFAULT 0,
    locked_until    REAL    NOT NULL DEFAULT 0,
    created_at      TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK ((role = 'student') = (student_id IS NOT NULL))
);
CREATE TABLE IF NOT EXISTS signup_requests (
    request_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT    NOT NULL UNIQUE COLLATE NOCASE,
    password_hash BLOB    NOT NULL,
    salt          BLOB    NOT NULL,
    role          TEXT    NOT NULL CHECK (role IN ('faculty', 'student')),
    student_name  TEXT,
    semester      INTEGER,
    created_at    TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""


@contextmanager
def connect():
    """Open a connection, commit on success, roll back on error, always close."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def init_db():
    with connect() as conn:
        conn.executescript(SCHEMA)


def query(sql, params=()):
    with connect() as conn:
        return [dict(row) for row in conn.execute(sql, params)]


def list_students():
    return query("SELECT * FROM students ORDER BY usn")


def get_student(student_id):
    rows = query("SELECT * FROM students WHERE student_id = ?", (student_id,))
    return rows[0] if rows else None


def add_student(usn, name, semester):
    usn, name = usn.strip().upper(), " ".join(name.split())
    if not usn or not name:
        raise ValueError("USN and student name are required.")
    try:
        with connect() as conn:
            return conn.execute(
                "INSERT INTO students (usn, student_name, semester) VALUES (?, ?, ?)",
                (usn, name, semester),
            ).lastrowid
    except sqlite3.IntegrityError:
        raise ValueError(f"A student with USN {usn} already exists, or the semester is invalid.")


def validate_marks(obtained, maximum):
    """Feature 2: return an error message, or None if the marks are valid."""
    if obtained is None or maximum is None:
        return "Enter both marks obtained and maximum marks."
    if maximum <= 0:
        return "Maximum marks must be greater than 0."
    if obtained < 0:
        return "Marks obtained cannot be negative."
    if obtained > maximum:
        return f"Marks obtained ({obtained:g}) cannot exceed maximum marks ({maximum:g})."
    return None


def add_mark(student_id, subject_code, subject_name, assessment, obtained, maximum):
    code = subject_code.strip().upper()
    name = " ".join(subject_name.split())
    if not code or not name:
        raise ValueError("Subject code and subject name are required.")
    error = validate_marks(obtained, maximum)
    if error:
        raise ValueError(error)
    with connect() as conn:
        known = conn.execute(
            "SELECT subject_name FROM marks WHERE subject_code = ? LIMIT 1", (code,)
        ).fetchone()
        if known and known["subject_name"].lower() != name.lower():
            raise ValueError(f"{code} is already recorded as '{known['subject_name']}'.")
        if known:
            name = known["subject_name"]
        try:
            conn.execute(
                "INSERT INTO marks (student_id, subject_code, subject_name, assessment,"
                " marks_obtained, maximum_marks) VALUES (?, ?, ?, ?, ?, ?)",
                (student_id, code, name, assessment, obtained, maximum),
            )
        except sqlite3.IntegrityError:
            raise ValueError(
                f"{assessment} marks for {code} already exist. Edit them under Student Report."
            )


def get_marks(student_id):
    return query(
        "SELECT * FROM marks WHERE student_id = ? ORDER BY subject_code, assessment",
        (student_id,),
    )


def all_marks():
    return query(
        "SELECT s.usn, s.student_name, s.semester, m.* FROM marks m"
        " JOIN students s USING (student_id) ORDER BY s.usn, m.subject_code"
    )


def update_mark(mark_id, obtained, maximum):
    error = validate_marks(obtained, maximum)
    if error:
        raise ValueError(error)
    with connect() as conn:
        conn.execute(
            "UPDATE marks SET marks_obtained = ?, maximum_marks = ? WHERE mark_id = ?",
            (obtained, maximum, mark_id),
        )


def delete_mark(mark_id):
    with connect() as conn:
        conn.execute("DELETE FROM marks WHERE mark_id = ?", (mark_id,))

"""Login and user accounts. Passwords are stored only as salted PBKDF2 hashes."""
import hashlib
import hmac
import os
import sqlite3
import time

import db

ITERATIONS = 600_000
MIN_PASSWORD = 8
MAX_ATTEMPTS = 5
LOCK_SECONDS = 60


def _hash(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt, ITERATIONS)


def _check_password(password):
    if len(password) < MIN_PASSWORD:
        raise ValueError(f"Password must be at least {MIN_PASSWORD} characters.")


def has_users():
    return bool(db.query("SELECT 1 FROM users LIMIT 1"))


def create_user(username, password, role, student_id=None):
    username = username.strip()
    if not username:
        raise ValueError("Username is required.")
    _check_password(password)
    salt = os.urandom(16)
    try:
        with db.connect() as conn:
            conn.execute(
                "INSERT INTO users (username, password_hash, salt, role, student_id)"
                " VALUES (?, ?, ?, ?, ?)",
                (username, _hash(password, salt), salt, role, student_id),
            )
    except sqlite3.IntegrityError:
        raise ValueError("That username is taken, or the student already has a login.")


def create_first_faculty(username, password):
    """Only works while the users table is empty (first-run setup)."""
    if has_users():
        raise ValueError("Setup is already complete. Please sign in.")
    create_user(username, password, "faculty")


def request_signup(username, password, role, student_name=None, semester=None):
    """Save a sign-up for faculty to approve. A student's username is their USN."""
    username = username.strip()
    if role == "student":
        username = username.upper()
        student_name = " ".join((student_name or "").split())
        if not student_name:
            raise ValueError("Student name is required.")
    if not username:
        raise ValueError("Username is required." if role == "faculty" else "USN is required.")
    _check_password(password)
    if db.query("SELECT 1 FROM users WHERE username = ?", (username,)):
        raise ValueError("That account already exists. Please sign in.")
    salt = os.urandom(16)
    try:
        with db.connect() as conn:
            conn.execute(
                "INSERT INTO signup_requests (username, password_hash, salt, role,"
                " student_name, semester) VALUES (?, ?, ?, ?, ?, ?)",
                (username, _hash(password, salt), salt, role, student_name, semester),
            )
    except sqlite3.IntegrityError:
        raise ValueError("A request for that account is already waiting for approval.")


def pending_requests():
    return db.query(
        "SELECT r.request_id, r.username, r.role, r.student_name, r.semester,"
        " s.student_name AS recorded_name FROM signup_requests r"
        " LEFT JOIN students s ON r.role = 'student' AND s.usn = r.username"
        " ORDER BY r.request_id")


def approve_signup(request_id):
    """Turn a request into a login, adding the student record if it is new."""
    try:
        with db.connect() as conn:
            r = conn.execute("SELECT * FROM signup_requests WHERE request_id = ?",
                             (request_id,)).fetchone()
            if r is None:
                raise ValueError("That request no longer exists.")
            student_id = None
            if r["role"] == "student":
                found = conn.execute("SELECT student_id FROM students WHERE usn = ?",
                                     (r["username"],)).fetchone()
                student_id = found["student_id"] if found else conn.execute(
                    "INSERT INTO students (usn, student_name, semester) VALUES (?, ?, ?)",
                    (r["username"], r["student_name"], r["semester"])).lastrowid
            conn.execute(
                "INSERT INTO users (username, password_hash, salt, role, student_id)"
                " VALUES (?, ?, ?, ?, ?)",
                (r["username"], r["password_hash"], r["salt"], r["role"], student_id))
            conn.execute("DELETE FROM signup_requests WHERE request_id = ?", (request_id,))
    except sqlite3.IntegrityError:
        raise ValueError("A login already exists for this account. Reject the request.")


def reject_signup(request_id):
    with db.connect() as conn:
        conn.execute("DELETE FROM signup_requests WHERE request_id = ?", (request_id,))


def get_user(user_id):
    rows = db.query(
        "SELECT user_id, username, role, student_id FROM users WHERE user_id = ?", (user_id,)
    )
    return rows[0] if rows else None


def authenticate(username, password):
    """Return (user, None) on success or (None, error message) on failure."""
    bad = "Incorrect username or password."
    rows = db.query("SELECT * FROM users WHERE username = ?", (username.strip(),))
    if not rows:
        pending = db.query("SELECT password_hash, salt FROM signup_requests"
                           " WHERE username = ?", (username.strip(),))
        if pending:
            if hmac.compare_digest(_hash(password, pending[0]["salt"]),
                                   pending[0]["password_hash"]):
                return None, "Your account is waiting for faculty approval."
            return None, bad
        _hash(password, b"0" * 16)  # same work, so timing does not reveal usernames
        return None, bad
    row = rows[0]
    if row["locked_until"] > time.time():
        return None, "Too many failed attempts. Try again in a minute."
    if not hmac.compare_digest(_hash(password, row["salt"]), row["password_hash"]):
        attempts = row["failed_attempts"] + 1
        locked = time.time() + LOCK_SECONDS if attempts >= MAX_ATTEMPTS else 0
        with db.connect() as conn:
            conn.execute(
                "UPDATE users SET failed_attempts = ?, locked_until = ? WHERE user_id = ?",
                (0 if locked else attempts, locked, row["user_id"]),
            )
        return None, bad
    with db.connect() as conn:
        conn.execute(
            "UPDATE users SET failed_attempts = 0, locked_until = 0 WHERE user_id = ?",
            (row["user_id"],),
        )
    return get_user(row["user_id"]), None


def change_password(user_id, current, new):
    user = get_user(user_id)
    if user is None or authenticate(user["username"], current)[0] is None:
        raise ValueError("Current password is incorrect.")
    _check_password(new)
    salt = os.urandom(16)
    with db.connect() as conn:
        conn.execute(
            "UPDATE users SET password_hash = ?, salt = ? WHERE user_id = ?",
            (_hash(new, salt), salt, user_id),
        )

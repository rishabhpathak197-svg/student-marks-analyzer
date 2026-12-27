import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import auth  # noqa: E402
import db  # noqa: E402
import grades  # noqa: E402


@pytest.fixture(autouse=True)
def temp_db(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "marks.db")
    db.init_db()


def test_marks_validation():
    sid = db.add_student("t1", "Test", 3)
    for obtained, maximum in [(51, 50), (-1, 50), (0, 0), (None, 50)]:
        with pytest.raises(ValueError):
            db.add_mark(sid, "C1", "Subject", "IA1", obtained, maximum)
    db.add_mark(sid, "C1", "Subject", "IA1", 50, 50)
    with pytest.raises(ValueError):  # duplicate entry
        db.add_mark(sid, "c1", "Subject", "IA1", 10, 50)


def test_duplicate_usn_is_case_insensitive():
    db.add_student("abc1", "One", 1)
    with pytest.raises(ValueError):
        db.add_student("ABC1", "Two", 1)


def test_totals_grade_and_stats():
    sid = db.add_student("t1", "Test", 3)
    db.add_mark(sid, "C1", "One", "IA1", 45, 50)
    db.add_mark(sid, "C2", "Two", "IA1", 20, 50)
    marks = db.get_marks(sid)
    assert grades.overall(marks) == {
        "obtained": 65, "maximum": 100, "percentage": 65.0, "grade": "B+"}
    s = grades.stats(grades.subject_summary(marks))
    assert (s["highest"]["Code"], s["lowest"]["Code"], s["average"]) == ("C1", "C2", 65.0)


@pytest.mark.parametrize("pct,letter", [(90, "O"), (89.99, "A+"), (40, "P"), (39.99, "F")])
def test_grade_boundaries(pct, letter):
    assert grades.grade(pct) == letter


def test_login_hashing_and_lockout():
    auth.create_first_faculty("admin", "password123")
    with pytest.raises(ValueError):
        auth.create_first_faculty("other", "password123")
    stored = db.query("SELECT password_hash FROM users")[0]["password_hash"]
    assert b"password123" not in stored
    assert auth.authenticate("ADMIN", "password123")[0]["role"] == "faculty"
    for _ in range(auth.MAX_ATTEMPTS):
        assert auth.authenticate("admin", "wrong")[0] is None
    assert auth.authenticate("admin", "password123")[0] is None  # locked


def test_csv_safe():
    assert grades.csv_safe("=1+1") == "'=1+1"
    assert grades.csv_safe("Maths") == "Maths"
    assert grades.csv_safe(42) == 42


def test_signup_needs_approval():
    auth.create_first_faculty("admin", "password123")
    auth.request_signup("u1", "studentpass", "student", "New Student", 3)
    assert "approval" in auth.authenticate("U1", "studentpass")[1]
    assert db.list_students() == []  # nothing added until approved
    auth.approve_signup(auth.pending_requests()[0]["request_id"])
    user = auth.authenticate("u1", "studentpass")[0]
    assert user["role"] == "student"
    assert db.get_student(user["student_id"])["usn"] == "U1"
    with pytest.raises(ValueError):
        auth.request_signup("u1", "otherpass1", "student", "Someone", 3)

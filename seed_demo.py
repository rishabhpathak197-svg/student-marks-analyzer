"""Optional: load fictional sample students and marks (no logins are created)."""
import db

STUDENTS = [("DEMO001", "Asha Demo"), ("DEMO002", "Bharat Demo"), ("DEMO003", "Chitra Demo")]
SUBJECTS = [("DEMO101", "Database Management"), ("DEMO102", "Operating Systems"),
            ("DEMO103", "Algorithms"), ("DEMO104", "Computer Networks")]
SCORES = [[46, 41, 38, 27], [33, 29, 44, 36], [48, 45, 47, 42]]

db.init_db()
if db.list_students():
    raise SystemExit("Database already has students; nothing loaded.")
for (usn, name), scores in zip(STUDENTS, SCORES):
    sid = db.add_student(usn, name, 5)
    for (code, subject), score in zip(SUBJECTS, scores):
        db.add_mark(sid, code, subject, "IA1", score, 50)
print("Loaded 3 demo students.")

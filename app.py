"""Student Marks and Grade Analyzer - Streamlit UI."""
import pandas as pd
import streamlit as st

import auth
import db
import grades

ASSESSMENTS = ["IA1", "IA2", "IA3", "Assignment", "Quiz", "Lab"]

st.set_page_config(page_title="Marks and Grade Analyzer", page_icon="🎓", layout="wide")
db.init_db()


def flash(message):
    """Show a success message after the next rerun."""
    st.session_state["flash"] = message
    st.rerun()


def label(student):
    return f"{student['usn']} - {student['student_name']}"


# ---------- login ----------

def sign_in_form():
    with st.form("login"):
        username = st.text_input("Username (students: your USN)")
        password = st.text_input("Password", type="password")
        if st.form_submit_button("Sign in", type="primary", width="stretch"):
            user, error = auth.authenticate(username, password)
            if user:
                st.session_state["user_id"] = user["user_id"]
                st.rerun()
            st.error(error)


def sign_up_form():
    first = not auth.has_users()
    if first:
        st.info("No accounts yet. The first account is the faculty administrator.")
        role = "faculty"
    else:
        role = st.radio("I am a", ["Student", "Faculty"], horizontal=True).lower()
    with st.form("signup"):
        name = semester = None
        if role == "student":
            username = st.text_input("USN")
            name = st.text_input("Full name")
            semester = int(st.number_input("Semester", 1, 8, 1))
        else:
            username = st.text_input("Choose a username")
        password = st.text_input("Choose a password (8+ characters)", type="password")
        confirm = st.text_input("Confirm password", type="password")
        if st.form_submit_button("Sign up", type="primary", width="stretch"):
            if password != confirm:
                st.error("Passwords do not match.")
                return
            try:
                if first:
                    auth.create_first_faculty(username, password)
                    flash("Account created. Please sign in.")
                auth.request_signup(username, password, role, name, semester)
                flash("Request sent. You can sign in once faculty approve it.")
            except ValueError as e:
                st.error(str(e))


def login_page():
    _, mid, _ = st.columns([1, 1.4, 1])
    with mid:
        st.title("🎓 Marks and Grade Analyzer")
        st.caption("For students and faculty.")
        if msg := st.session_state.pop("flash", None):
            st.success(msg)
        signin, signup = st.tabs(["Sign in", "Sign up"])
        with signin:
            sign_in_form()
        with signup:
            sign_up_form()


# ---------- shared report ----------

def report(student):
    marks = db.get_marks(student["student_id"])
    st.subheader(label(student))
    st.caption(f"Semester {student['semester']}")
    if not marks:
        st.info("No marks recorded yet.")
        return marks

    total = grades.overall(marks)
    a, b, c = st.columns(3)
    a.metric("Total", f"{total['obtained']:g} / {total['maximum']:g}")
    b.metric("Percentage", f"{total['percentage']:.2f}%")
    c.metric("Grade", total["grade"])

    subjects = grades.subject_summary(marks)
    s = grades.stats(subjects)
    a, b, c = st.columns(3)
    a.metric("Highest", f"{s['highest']['Percentage']:.2f}%")
    a.caption(s["highest"]["Subject"])
    b.metric("Lowest", f"{s['lowest']['Percentage']:.2f}%")
    b.caption(s["lowest"]["Subject"])
    c.metric("Subject average", f"{s['average']:.2f}%")

    st.markdown("#### Subject summary")
    df = pd.DataFrame(subjects)
    st.dataframe(df, hide_index=True, width="stretch")
    st.download_button(
        "Download report (CSV)", df.map(grades.csv_safe).to_csv(index=False),
        file_name=f"report_{student['usn']}.csv", mime="text/csv")
    st.bar_chart(df, x="Code", y="Percentage")

    threshold = st.slider("Flag subjects below (%)", 40, 90, 60)
    weak = [x for x in subjects if x["Percentage"] < threshold]
    if weak:
        st.warning("Needs improvement: " + ", ".join(
            f"{x['Subject']} ({x['Percentage']:.1f}%)" for x in weak))
    else:
        st.success(f"Every subject is at or above {threshold}%.")

    st.markdown("#### All assessments")
    st.dataframe(
        pd.DataFrame(marks)[["subject_code", "subject_name", "assessment",
                             "marks_obtained", "maximum_marks"]],
        hide_index=True, width="stretch")
    return marks


# ---------- faculty pages ----------

def dashboard_page():
    st.header("Class overview")
    students, marks = db.list_students(), db.all_marks()
    a, b, c = st.columns(3)
    a.metric("Students", len(students))
    b.metric("Marks entries", len(marks))
    c.metric("Subjects", len({m["subject_code"] for m in marks}))
    if not marks:
        st.info("Add students and marks to see the analysis.")
        return

    semester = st.selectbox("Semester", sorted({m["semester"] for m in marks}))
    marks = [m for m in marks if m["semester"] == semester]

    rows = []
    for s in students:
        own = [m for m in marks if m["student_id"] == s["student_id"]]
        if own:
            t = grades.overall(own)
            rows.append({"USN": s["usn"], "Name": s["student_name"],
                         "Percentage": t["percentage"], "Grade": t["grade"]})
    st.markdown("#### Student ranking")
    st.dataframe(pd.DataFrame(rows).sort_values("Percentage", ascending=False),
                 hide_index=True, width="stretch")

    subjects = []
    for code in sorted({m["subject_code"] for m in marks}):
        own = [m for m in marks if m["subject_code"] == code]
        per_student = [grades.overall([m for m in own if m["student_id"] == sid])["percentage"]
                       for sid in {m["student_id"] for m in own}]
        subjects.append({"Code": code, "Subject": own[0]["subject_name"],
                         "Highest %": max(per_student), "Lowest %": min(per_student),
                         "Average %": round(sum(per_student) / len(per_student), 2)})
    st.markdown("#### Subject analysis")
    df = pd.DataFrame(subjects)
    st.dataframe(df, hide_index=True, width="stretch")
    st.bar_chart(df, x="Code", y="Average %")


def add_page():
    st.header("Add student and marks")
    tab_student, tab_marks = st.tabs(["New student", "Enter marks"])
    with tab_student:
        with st.form("student"):
            usn = st.text_input("USN")
            name = st.text_input("Student name")
            semester = st.number_input("Semester", 1, 8, 1)
            if st.form_submit_button("Add student", type="primary"):
                try:
                    db.add_student(usn, name, int(semester))
                    flash(f"Added {name.strip()}.")
                except ValueError as e:
                    st.error(str(e))
    with tab_marks:
        students = db.list_students()
        if not students:
            st.info("Add a student first.")
            return
        with st.form("marks"):
            student = st.selectbox("Student", students, format_func=label)
            code = st.text_input("Subject code")
            subject = st.text_input("Subject name")
            assessment = st.selectbox("Assessment", ASSESSMENTS)
            a, b = st.columns(2)
            obtained = a.number_input("Marks obtained", value=None, step=0.5)
            maximum = b.number_input("Maximum marks", value=50.0, step=0.5)
            if st.form_submit_button("Save marks", type="primary"):
                try:
                    db.add_mark(student["student_id"], code, subject, assessment,
                                obtained, maximum)
                    flash(f"Saved {assessment} marks for {student['student_name']}.")
                except ValueError as e:
                    st.error(str(e))


def report_page():
    st.header("Student report")
    students = db.list_students()
    if not students:
        st.info("No students yet.")
        return
    student = st.selectbox("Student", students, format_func=label)
    marks = report(student)
    if not marks:
        return
    with st.expander("Edit or delete a marks entry"):
        entry = st.selectbox(
            "Entry", marks,
            format_func=lambda m: f"{m['subject_code']} {m['assessment']}: "
                                  f"{m['marks_obtained']:g}/{m['maximum_marks']:g}")
        key = entry["mark_id"]
        a, b = st.columns(2)
        obtained = a.number_input("Marks obtained", value=entry["marks_obtained"], key=f"o{key}")
        maximum = b.number_input("Maximum marks", value=entry["maximum_marks"], key=f"m{key}")
        sure = st.checkbox("Confirm deletion", key=f"d{key}")
        a, b = st.columns(2)
        if a.button("Update", type="primary"):
            try:
                db.update_mark(key, obtained, maximum)
                flash("Marks updated.")
            except ValueError as e:
                st.error(str(e))
        if b.button("Delete", disabled=not sure):
            db.delete_mark(key)
            flash("Entry deleted.")


def accounts_page():
    st.header("User accounts")
    st.markdown("#### Sign-up requests")
    requests = auth.pending_requests()
    if not requests:
        st.caption("No requests waiting.")
    for r in requests:
        key = r["request_id"]
        info, yes, no = st.columns([4, 1, 1])
        text = f"{r['username']} ({r['role']})"
        if r["role"] == "student":
            text += f" | {r['student_name']}, semester {r['semester']}"
            if r["recorded_name"]:
                text += f" | name on record: {r['recorded_name']}"
        info.text(text)
        if yes.button("Approve", key=f"yes{key}", type="primary"):
            try:
                auth.approve_signup(key)
                flash(f"Approved {r['username']}.")
            except ValueError as e:
                st.error(str(e))
        if no.button("Reject", key=f"no{key}"):
            auth.reject_signup(key)
            flash(f"Rejected {r['username']}.")
    st.markdown("#### Existing accounts")
    st.dataframe(pd.DataFrame(db.query(
        "SELECT u.username, u.role, s.usn, u.created_at FROM users u"
        " LEFT JOIN students s USING (student_id) ORDER BY u.user_id")),
        hide_index=True, width="stretch")

    role = st.radio("New account type", ["student", "faculty"], horizontal=True)
    student = None
    if role == "student":
        free = db.query("SELECT * FROM students WHERE student_id NOT IN"
                        " (SELECT student_id FROM users WHERE student_id IS NOT NULL)")
        if not free:
            st.info("Every student already has a login.")
            return
        student = st.selectbox("Student", free, format_func=label)
    with st.form("account"):
        if student:
            username = student["usn"]
            st.write(f"Username: **{username}**")
        else:
            username = st.text_input("Username")
        password = st.text_input("Temporary password (8+ characters)", type="password")
        if st.form_submit_button("Create account", type="primary"):
            try:
                auth.create_user(username, password, role,
                                 student["student_id"] if student else None)
                flash(f"Login created for {username}.")
            except ValueError as e:
                st.error(str(e))


def password_page(user):
    st.header("Change password")
    with st.form("password"):
        current = st.text_input("Current password", type="password")
        new = st.text_input("New password (8+ characters)", type="password")
        confirm = st.text_input("Confirm new password", type="password")
        if st.form_submit_button("Change password", type="primary"):
            if new != confirm:
                st.error("New passwords do not match.")
            else:
                try:
                    auth.change_password(user["user_id"], current, new)
                    flash("Password changed.")
                except ValueError as e:
                    st.error(str(e))


# ---------- router ----------

def main():
    # Re-read the user on every run so deleted accounts lose access at once.
    user = auth.get_user(st.session_state.get("user_id"))
    if user is None:
        login_page()
        return

    if user["role"] == "faculty":
        pages = {"Dashboard": dashboard_page, "Add Student & Marks": add_page,
                 "Student Report": report_page, "User Accounts": accounts_page}
    else:
        def my_marks():
            st.header("My marks")
            report(db.get_student(user["student_id"]))
        pages = {"My Marks": my_marks}
    pages["Change Password"] = lambda: password_page(user)

    with st.sidebar:
        st.title("🎓 Marks Analyzer")
        st.write(f"Signed in as **{user['username']}** ({user['role']})")
        choice = st.radio("Navigate", list(pages))
        if st.button("Sign out", width="stretch"):
            st.session_state.clear()
            st.rerun()

    if msg := st.session_state.pop("flash", None):
        st.success(msg)
    pages[choice]()


main()

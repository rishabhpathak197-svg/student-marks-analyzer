"""Features 4 and 5: totals, percentage, grade and statistics."""

# (minimum percentage, grade) - VTU-style 10 point scale. Edit to match your scheme.
GRADE_BANDS = [
    (90, "O"), (80, "A+"), (70, "A"), (60, "B+"),
    (55, "B"), (50, "C"), (40, "P"), (0, "F"),
]


def percentage(obtained, maximum):
    return round(obtained / maximum * 100, 2) if maximum else 0.0


def grade(pct):
    return next(letter for floor, letter in GRADE_BANDS if pct >= floor)


def subject_summary(marks):
    """Combine every assessment of a subject into one row."""
    totals = {}
    for m in marks:
        row = totals.setdefault(
            m["subject_code"],
            {"Code": m["subject_code"], "Subject": m["subject_name"], "Obtained": 0, "Maximum": 0},
        )
        row["Obtained"] += m["marks_obtained"]
        row["Maximum"] += m["maximum_marks"]
    for row in totals.values():
        row["Percentage"] = percentage(row["Obtained"], row["Maximum"])
        row["Grade"] = grade(row["Percentage"])
    return list(totals.values())


def overall(marks):
    obtained = sum(m["marks_obtained"] for m in marks)
    maximum = sum(m["maximum_marks"] for m in marks)
    pct = percentage(obtained, maximum)
    return {"obtained": obtained, "maximum": maximum, "percentage": pct,
            "grade": grade(pct) if maximum else "-"}


def stats(subjects):
    """Highest, lowest and average over subject percentages."""
    if not subjects:
        return None
    return {
        "highest": max(subjects, key=lambda s: s["Percentage"]),
        "lowest": min(subjects, key=lambda s: s["Percentage"]),
        "average": round(sum(s["Percentage"] for s in subjects) / len(subjects), 2),
    }


def csv_safe(value):
    """Stop spreadsheet apps from running user-entered text as a formula."""
    if isinstance(value, str) and value.startswith(("=", "+", "-", "@")):
        return "'" + value
    return value

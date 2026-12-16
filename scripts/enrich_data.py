"""Enrich the Kaggle student-performance file with DERIVED university structure.

The source file (data/raw/student_performance.csv, 2,392 students) has no course,
department, semester or per-course attendance. This script generates them with a
fixed seed so every run is identical.

REAL fields (from the source file, never changed):
    StudentID, Age, Gender, Ethnicity, ParentalEducation, StudyTimeWeekly, Absences,
    Tutoring, ParentalSupport, Extracurricular, Sports, Music, Volunteering, GPA, GradeClass

DERIVED fields (generated here, marked "derived" everywhere):
    departments, courses (incl. credits and difficulty), semesters,
    student home department, enrollments (3-4 per student per semester),
    per-course grade points / letter grade / pass flag,
    per-course sessions held / sessions absent / attendance %.

Consistency rules with the real data:
    * The credit-weighted mean of a student's derived course grade points equals the real GPA
      (to within rounding; values are clipped to the 0-4 scale).
    * The derived per-course absences of a student add up exactly to the real Absences.
    * Letter grades use the same cut-offs as the real GradeClass (A>=3.5, B>=3.0, C>=2.5, D>=2.0, F<2.0).
"""
from __future__ import annotations

import shutil
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 42  # fixed seed -> reproducible derived data
ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "student_performance.csv"
STAGING = ROOT / "data" / "staging"

# --- derived reference data -------------------------------------------------------------
DEPARTMENTS = pd.DataFrame(
    [
        (1, "CS", "Computer Science"),
        (2, "MATH", "Mathematics & Statistics"),
        (3, "BUS", "Business & Economics"),
        (4, "BIO", "Life Sciences"),
    ],
    columns=["dept_id", "dept_code", "dept_name"],
)

# course_id, code, name, dept_id, credits, difficulty (grade-point offset, derived)
COURSES = pd.DataFrame(
    [
        (101, "CS101", "Programming Fundamentals", 1, 4, 0.15),
        (102, "CS201", "Data Structures", 1, 4, -0.10),
        (103, "CS301", "Database Systems", 1, 3, 0.00),
        (201, "MA101", "Calculus I", 2, 4, -0.20),
        (202, "MA201", "Linear Algebra", 2, 3, -0.05),
        (203, "MA202", "Probability & Statistics", 2, 3, 0.05),
        (301, "BU101", "Principles of Management", 3, 3, 0.25),
        (302, "BU201", "Financial Accounting", 3, 3, -0.05),
        (303, "BU202", "Microeconomics", 3, 3, 0.05),
        (401, "BI101", "General Biology", 4, 4, 0.10),
        (402, "BI201", "Genetics", 4, 3, -0.10),
        (403, "BI202", "Biochemistry", 4, 4, -0.15),
    ],
    columns=["course_id", "course_code", "course_name", "dept_id", "credits", "difficulty"],
)
COURSES["level"] = COURSES["course_code"].str[2].astype(int)  # 1xx / 2xx / 3xx
COURSES["sessions_per_semester"] = np.where(COURSES["credits"] == 4, 40, 30)  # derived

SEMESTERS = pd.DataFrame(
    [
        (1, "FA2024", "2024-25", "Fall", "2024-09-02", "2024-12-20"),
        (2, "SP2025", "2024-25", "Spring", "2025-01-13", "2025-05-09"),
    ],
    columns=["semester_id", "semester_code", "academic_year", "term", "start_date", "end_date"],
)


def letter(gp: np.ndarray) -> np.ndarray:
    """Same cut-offs as the real GradeClass column."""
    return np.select([gp >= 3.5, gp >= 3.0, gp >= 2.5, gp >= 2.0], ["A", "B", "C", "D"], "F")


def main() -> None:
    rng = np.random.default_rng(SEED)
    students = pd.read_csv(RAW)
    assert len(students) == 2392, f"expected 2,392 students, got {len(students)}"
    course_by_id = COURSES.set_index("course_id")

    # derived: home department per student
    home_dept = rng.choice(DEPARTMENTS["dept_id"], size=len(students), p=[0.30, 0.25, 0.25, 0.20])
    student_dept = pd.DataFrame({"student_id": students["StudentID"], "home_dept_id": home_dept})

    rows = []
    enrollment_id = 1
    for stu, dept in zip(students.itertuples(index=False), home_dept):
        n_sem = rng.choice([3, 4], size=2)  # 3-4 enrollments per semester (derived)
        total = int(n_sem.sum())
        home = COURSES.loc[COURSES["dept_id"] == dept, "course_id"].to_numpy()
        other = COURSES.loc[COURSES["dept_id"] != dept, "course_id"].to_numpy()
        picked = np.concatenate([home, rng.choice(other, size=total - len(home), replace=False)])
        # lower-level courses tend to be taken first (level + noise, so every course runs in both semesters)
        order = np.argsort(course_by_id.loc[picked, "level"].to_numpy() + rng.uniform(0, 2.5, total))
        picked = picked[order]
        sem_ids = np.array([1] * n_sem[0] + [2] * n_sem[1])

        c = course_by_id.loc[picked]
        credits = c["credits"].to_numpy()
        sessions = c["sessions_per_semester"].to_numpy()

        # derived per-course absences: split the REAL yearly absences across enrollments
        absent = rng.multinomial(int(stu.Absences), sessions / sessions.sum())

        # derived per-course grade points centred on the REAL GPA
        gp = (
            stu.GPA
            + c["difficulty"].to_numpy()
            - 0.02 * (absent - absent.mean())
            + rng.normal(0, 0.35, total)
        )
        for _ in range(20):  # re-centre so the credit-weighted mean equals the real GPA
            gp = np.clip(gp + (stu.GPA - np.average(gp, weights=credits)), 0.0, 4.0)
        gp = np.round(gp, 2)

        for i in range(total):
            rows.append(
                {
                    "enrollment_id": enrollment_id,
                    "student_id": stu.StudentID,
                    "course_id": int(picked[i]),
                    "semester_id": int(sem_ids[i]),
                    "grade_points": gp[i],
                    "letter_grade": letter(gp[i : i + 1])[0],
                    "passed": int(gp[i] >= 2.0),
                    "sessions_held": int(sessions[i]),
                    "sessions_absent": int(absent[i]),
                    "attendance_pct": round(100 * (1 - absent[i] / sessions[i]), 2),
                }
            )
            enrollment_id += 1

    enrollments = pd.DataFrame(rows)

    # --- consistency report -------------------------------------------------------------
    e = enrollments.merge(COURSES[["course_id", "credits"]], on="course_id")
    e["wgp"] = e["grade_points"] * e["credits"]
    agg = e.groupby("student_id").agg(wgp=("wgp", "sum"), cr=("credits", "sum"), ab=("sessions_absent", "sum"))
    agg = agg.join(students.set_index("StudentID")[["GPA", "Absences"]])
    gpa_err = (agg["wgp"] / agg["cr"] - agg["GPA"]).abs()
    assert (agg["ab"] == agg["Absences"]).all(), "derived absences must sum to real Absences"
    per_sem = enrollments.groupby(["student_id", "semester_id"]).size()
    assert per_sem.between(3, 4).all()

    # --- write staging CSVs (one folder per Hive external table) -------------------------
    if STAGING.exists():
        shutil.rmtree(STAGING)
    outputs = {
        "students": students,  # REAL
        "student_home_dept": student_dept,  # derived
        "departments": DEPARTMENTS,  # derived
        "courses": COURSES.drop(columns=["level"]),  # derived
        "semesters": SEMESTERS,  # derived
        "enrollments": enrollments,  # derived
    }
    for name, df in outputs.items():
        folder = STAGING / name
        folder.mkdir(parents=True)
        df.to_csv(folder / f"{name}.csv", index=False, lineterminator="\n")
        print(f"  {name:<18} {len(df):>6} rows -> data/staging/{name}/{name}.csv")

    print(
        f"\nConsistency: mean |course-GPA - real GPA| = {gpa_err.mean():.4f}, "
        f"max = {gpa_err.max():.4f}; absences match real Absences for all {len(agg)} students; "
        f"{len(enrollments)} enrollments ({len(enrollments) / len(students) / 2:.2f} per student per semester)."
    )


if __name__ == "__main__":
    main()

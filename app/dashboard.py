"""Student Academic Performance dashboard (Streamlit + Plotly).

Data source: runs the six HiveQL queries in hive/queries/ against HiveServer2 (PyHive);
if Hive is unreachable it falls back to the exported results in outputs/*.csv.

    streamlit run app/dashboard.py        (or: make dashboard)
"""
from __future__ import annotations

import socket
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from hive_client import HIVE_HOST, HIVE_PORT, query_df, read_sql_file  # noqa: E402

QUERY_DIR = ROOT / "hive" / "queries"
OUT_DIR = ROOT / "outputs"
QUERIES = {
    "q1": "q1_gpa_gradeclass_by_demographics",
    "q2": "q2_absences_vs_gpa",
    "q3": "q3_study_time_vs_gpa",
    "q4": "q4_tutoring_parental_support",
    "q5": "q5_department_course_pass_rates",
    "q6": "q6_at_risk_students",
}
DQ_SQL = ("SELECT check_name, table_name, check_type, failed_rows, status, run_ts "
          "FROM dq_report ORDER BY check_type, check_name")

# ---- palette (validated reference palette, light steps) ------------------------------
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
DEPT_ORDER = ["Computer Science", "Mathematics & Statistics", "Business & Economics", "Life Sciences"]
DEPT_COLORS = dict(zip(DEPT_ORDER, SERIES))          # colour follows the entity, never its rank
GENDER_COLORS = {"Female": SERIES[0], "Male": SERIES[1]}
TUTOR_COLORS = {"Yes": SERIES[0], "No": SERIES[1]}
# A..F is ordinal with polarity -> diverging blue <-> red with a grey midpoint (C)
GRADE_COLORS = {"A": "#1b64be", "B": "#6aabf1", "C": "#bdbdbd", "D": "#f29b9b", "F": "#ec4647"}
SINGLE = SERIES[0]
RISK = "#ec4647"
GRADES = list(GRADE_COLORS)

DERIVED_NOTE = (
    "**Derived-data disclaimer.** The source dataset (2,392 students) contains only student-level "
    "fields (GPA, GradeClass, Absences, study time, support, demographics). **Departments, courses, "
    "semesters, enrollments, per-course grades and per-course attendance are DERIVED** by "
    "`scripts/enrich_data.py` (fixed seed 42) so that each student's course grades average to the real "
    "GPA and per-course absences sum to the real Absences. Treat course/department/semester results "
    "as illustrative, not as real institutional records."
)

st.set_page_config(page_title="Student Performance DW", page_icon=":mortar_board:", layout="wide")


# ---- data loading -------------------------------------------------------------------------
def _load_from_hive() -> dict[str, pd.DataFrame]:
    jobs = {key: read_sql_file(QUERY_DIR / f"{name}.hql") for key, name in QUERIES.items()}
    jobs["dq"] = DQ_SQL
    with ThreadPoolExecutor(max_workers=3) as pool:  # one HiveServer2 session per query
        futures = {key: pool.submit(query_df, sql) for key, sql in jobs.items()}
        return {key: f.result() for key, f in futures.items()}


def _read(path: Path) -> pd.DataFrame:
    # keep the category label "None" (e.g. parental_support) instead of turning it into NaN
    return pd.read_csv(path, keep_default_na=False, na_values=[""])


def _load_from_csv() -> dict[str, pd.DataFrame]:
    data = {key: _read(OUT_DIR / f"{name}.csv") for key, name in QUERIES.items()}
    data["dq"] = _read(OUT_DIR / "dq_report.csv")
    return data


def hive_reachable(timeout: float = 1.0) -> bool:
    """Quick TCP probe so hosts without HiveServer2 (e.g. Streamlit Community Cloud) skip straight to CSV."""
    try:
        with socket.create_connection((HIVE_HOST, HIVE_PORT), timeout=timeout):
            return True
    except OSError:
        return False


@st.cache_data(ttl=3600, show_spinner="Running HiveQL queries on HiveServer2 ...")
def load_data(prefer_hive: bool) -> tuple[dict[str, pd.DataFrame], str, str]:
    if prefer_hive and not hive_reachable():
        return (_load_from_csv(), "CSV fallback (outputs/*.csv)",
                f"HiveServer2 is not reachable at {HIVE_HOST}:{HIVE_PORT} from this host, so the "
                "dashboard shows the query results exported by `make load`.")
    if prefer_hive:
        try:
            return _load_from_hive(), "Hive (live, HiveServer2 via PyHive)", ""
        except Exception as exc:  # noqa: BLE001 - any connection/query error -> CSV fallback
            return _load_from_csv(), "CSV fallback (outputs/*.csv)", f"Hive unavailable: {exc}"
    return _load_from_csv(), "CSV (outputs/*.csv)", ""


# ---- helpers ------------------------------------------------------------------------------
def wavg(df: pd.DataFrame, value: str, weight: str = "students") -> float:
    w = df[weight].sum()
    return float((df[value] * df[weight]).sum() / w) if w else float("nan")


def regroup(df: pd.DataFrame, keys: list[str], avg_cols: list[str], sum_cols=("students",)) -> pd.DataFrame:
    """Re-aggregate pre-aggregated rows after filtering (weighted by student count)."""
    rows = []
    for k, g in df.groupby(keys, sort=False):
        k = k if isinstance(k, tuple) else (k,)
        row = dict(zip(keys, k))
        for c in sum_cols:
            row[c] = g[c].sum()
        for c in avg_cols:
            row[c] = wavg(g, c, sum_cols[0])
        rows.append(row)
    return pd.DataFrame(rows)


def style(fig: go.Figure, height: int = 360, legend: bool = True) -> go.Figure:
    fig.update_layout(
        height=height, margin=dict(l=8, r=8, t=84, b=8), barcornerradius=4, bargap=0.3,
        bargroupgap=0.08, plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
        font=dict(size=13), title_font=dict(size=15), hoverlabel=dict(font_size=13),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0, title_text=""),
        title=dict(y=0.97, yanchor="top"),
        showlegend=legend,
    )
    fig.update_xaxes(showgrid=False, linecolor="rgba(128,128,128,.4)")
    if fig.layout.xaxis.type is None and any(getattr(t, "orientation", None) != "h" for t in fig.data if t.type == "bar"):
        fig.update_xaxes(type="category")  # band labels like "00-04" must not be parsed as dates
    fig.update_yaxes(gridcolor="rgba(128,128,128,.18)", zeroline=False)
    fig.update_traces(marker_line_width=0, selector=dict(type="bar"))
    return fig


def kpi_row(items: list[tuple[str, str, str | None]]) -> None:
    for col, (label, value, help_text) in zip(st.columns(len(items)), items):
        col.metric(label, value, help=help_text)


def disclaimer() -> None:
    st.info(DERIVED_NOTE, icon=":material/info:")


# ---- sidebar: source + filters ---------------------------------------------------------------
st.sidebar.title("Student Performance DW")
page = st.sidebar.radio(
    "Page", ["Overview", "Attendance & Performance", "Course Outcomes", "At-Risk Students"]
)
source_choice = st.sidebar.radio("Data source", ["Hive (fallback to CSV)", "CSV only"],
                                 help="Hive runs the 6 HiveQL queries live; the first load takes ~1 min.")
if st.sidebar.button("Reload data"):
    load_data.clear()

data, source_label, source_error = load_data(source_choice.startswith("Hive"))
q1, q2, q3, q4, q5, q6, dq = (data[k] for k in ("q1", "q2", "q3", "q4", "q5", "q6", "dq"))

st.sidebar.subheader("Filters")
depts = st.sidebar.multiselect("Department (derived)", DEPT_ORDER, default=DEPT_ORDER)
semesters_all = sorted(q5["semester_code"].unique(), key=lambda s: (s[2:], s[:2] == "SP"))
sems = st.sidebar.multiselect("Semester (derived)", semesters_all, default=semesters_all)
st.sidebar.caption(f"Source: **{source_label}**")
if source_error:
    st.sidebar.info(source_error[:300])
st.sidebar.caption("Department filter = home department for student-level metrics, "
                   "course department for course metrics.")

if not depts or not sems:
    st.warning("Select at least one department and one semester.")
    st.stop()

f1 = q1[q1.home_dept_name.isin(depts)]
f2 = q2[q2.home_dept_name.isin(depts)]
f3 = q3[q3.home_dept_name.isin(depts)]
f4 = q4[q4.home_dept_name.isin(depts)]
f5 = q5[q5.course_dept_name.isin(depts) & q5.semester_code.isin(sems)]
f6 = q6[q6.home_dept_name.isin(depts) & q6.semester_code.isin(sems)]
SEM_NOTE = "Student-level metric (real GPA/absences): the semester filter does not apply here."

# =============================================================================================
if page == "Overview":
    st.title("University-Wide Student Academic Performance")
    disclaimer()
    students = int(f1.students.sum())
    pass_rate = 100 * f5.passed.sum() / f5.enrollments.sum()
    at_risk = f6.student_key.nunique()
    kpi_row([
        ("Students", f"{students:,}", "Real students in the selected home departments"),
        ("Average GPA", f"{wavg(f1, 'avg_gpa'):.2f}", "Real GPA (0-4)"),
        ("Course pass rate", f"{pass_rate:.1f}%", "Derived: course grade points >= 2.0"),
        ("At-risk students", f"{at_risk:,}", "GPA < 1.5 and Absences >= 20"),
    ])

    c1, c2 = st.columns(2)
    g = regroup(f1, ["ethnicity", "gender"], ["avg_gpa"])
    fig = px.bar(g, x="ethnicity", y="avg_gpa", color="gender", barmode="group",
                 color_discrete_map=GENDER_COLORS, title="Average GPA by ethnicity and gender (Q1)",
                 labels={"avg_gpa": "Average GPA", "ethnicity": ""},
                 hover_data={"students": True, "avg_gpa": ":.2f"})
    c1.plotly_chart(style(fig))

    dist = f1.groupby("ethnicity")[[f"grade_{g.lower()}" for g in GRADES]].sum()
    dist = (dist.div(dist.sum(axis=1), axis=0) * 100).reset_index().melt(
        id_vars="ethnicity", var_name="grade", value_name="pct")
    dist["grade"] = dist["grade"].str[-1].str.upper()
    fig = px.bar(dist, x="pct", y="ethnicity", color="grade", orientation="h",
                 category_orders={"grade": GRADES}, color_discrete_map=GRADE_COLORS,
                 title="GradeClass distribution by ethnicity (Q1)",
                 labels={"pct": "% of students", "ethnicity": ""}, hover_data={"pct": ":.1f"})
    fig.update_layout(bargap=0.35)
    c2.plotly_chart(style(fig))

    st.subheader("Data-quality report (04_dq_checks.hql -> dq_report)")
    passed = (dq.status == "PASS").sum()
    st.caption(f"{passed} of {len(dq)} checks passed.")
    st.dataframe(dq.drop(columns=["run_ts"], errors="ignore"), hide_index=True)

# =============================================================================================
elif page == "Attendance & Performance":
    st.title("Attendance & Performance")
    disclaimer()
    st.caption(SEM_NOTE)

    g2 = regroup(f2, ["absence_band"], ["avg_gpa", "pct_grade_f", "avg_attendance_pct"]).sort_values("absence_band")
    c1, c2 = st.columns(2)
    fig = px.bar(g2, x="absence_band", y="avg_gpa", title="Average GPA by absence band (Q2)",
                 labels={"absence_band": "Absences in school year", "avg_gpa": "Average GPA"},
                 hover_data={"students": True, "avg_gpa": ":.2f", "avg_attendance_pct": ":.1f"},
                 color_discrete_sequence=[SINGLE])
    c1.plotly_chart(style(fig, legend=False))
    fig = px.bar(g2, x="absence_band", y="pct_grade_f", title="% of students with GradeClass F (Q2)",
                 labels={"absence_band": "Absences in school year", "pct_grade_f": "% grade F"},
                 hover_data={"students": True, "pct_grade_f": ":.1f"}, color_discrete_sequence=[RISK])
    c2.plotly_chart(style(fig, legend=False))

    c3, c4 = st.columns(2)
    g3 = regroup(f3, ["study_band"], ["avg_gpa", "avg_study_hours", "pct_grade_ab"]).sort_values("study_band")
    fig = px.bar(g3, x="study_band", y="avg_gpa", title="Average GPA by weekly study time (Q3)",
                 labels={"study_band": "Study time per week", "avg_gpa": "Average GPA"},
                 hover_data={"students": True, "avg_gpa": ":.2f", "pct_grade_ab": ":.1f"},
                 color_discrete_sequence=[SINGLE])
    c3.plotly_chart(style(fig, legend=False))

    g4 = regroup(f4, ["tutoring", "parental_support", "support_level"], ["avg_gpa", "pct_gpa_2_plus"])
    g4 = g4.sort_values(["support_level", "tutoring"])
    fig = px.bar(g4, x="parental_support", y="avg_gpa", color="tutoring", barmode="group",
                 color_discrete_map=TUTOR_COLORS, category_orders={"tutoring": ["Yes", "No"]},
                 title="Average GPA by parental support and tutoring (Q4)",
                 labels={"parental_support": "Parental support", "avg_gpa": "Average GPA",
                         "tutoring": "Tutoring"},
                 hover_data={"students": True, "avg_gpa": ":.2f", "pct_gpa_2_plus": ":.1f"})
    c4.plotly_chart(style(fig))

    with st.expander("Table view (Q2-Q4, filtered)"):
        st.dataframe(g2, hide_index=True)
        st.dataframe(g3, hide_index=True)
        st.dataframe(g4.drop(columns="support_level"), hide_index=True)

# =============================================================================================
elif page == "Course Outcomes":
    st.title("Course Outcomes")
    disclaimer()
    enr = int(f5.enrollments.sum())
    kpi_row([
        ("Enrollments", f"{enr:,}", "Derived student-course-semester rows"),
        ("Pass rate", f"{100 * f5.passed.sum() / enr:.1f}%", "Course grade points >= 2.0"),
        ("Avg grade points", f"{(f5.avg_grade_points * f5.enrollments).sum() / enr:.2f}", None),
        ("Avg attendance", f"{(f5.avg_attendance_pct * f5.enrollments).sum() / enr:.1f}%", None),
    ])

    c1, c2 = st.columns([2, 3])
    d = f5.groupby("course_dept_name", as_index=False)[["enrollments", "passed"]].sum()
    d["pass_rate_pct"] = 100 * d.passed / d.enrollments
    fig = px.bar(d, y="course_dept_name", x="pass_rate_pct", color="course_dept_name", orientation="h",
                 color_discrete_map=DEPT_COLORS, category_orders={"course_dept_name": DEPT_ORDER},
                 title="Pass rate by department (Q5)",
                 labels={"course_dept_name": "", "pass_rate_pct": "Pass rate %"},
                 hover_data={"enrollments": True, "pass_rate_pct": ":.1f"})
    c1.plotly_chart(style(fig, legend=False))

    c = f5.groupby(["course_dept_name", "course_code", "course_name"], as_index=False)[
        ["enrollments", "passed"]].sum()
    c["pass_rate_pct"] = 100 * c.passed / c.enrollments
    c["label"] = c.course_code + "  " + c.course_name
    c = c.sort_values("pass_rate_pct")
    fig = px.bar(c, x="pass_rate_pct", y="label", color="course_dept_name", orientation="h",
                 color_discrete_map=DEPT_COLORS, category_orders={"course_dept_name": DEPT_ORDER},
                 title="Pass rate by course (Q5)",
                 labels={"pass_rate_pct": "Pass rate %", "label": "", "course_dept_name": "Department"},
                 hover_data={"enrollments": True, "pass_rate_pct": ":.1f"})
    fig.update_yaxes(categoryorder="array", categoryarray=c.label.tolist())
    c2.plotly_chart(style(fig, height=440))

    gd = f5.groupby("course_code")[[f"grade_{g.lower()}" for g in GRADES]].sum()
    gd = (gd.div(gd.sum(axis=1), axis=0) * 100).reset_index().melt(
        id_vars="course_code", var_name="grade", value_name="pct")
    gd["grade"] = gd["grade"].str[-1].str.upper()
    fig = px.bar(gd, x="course_code", y="pct", color="grade", category_orders={"grade": GRADES},
                 color_discrete_map=GRADE_COLORS, title="Grade distribution by course (Q5)",
                 labels={"pct": "% of enrollments", "course_code": ""}, hover_data={"pct": ":.1f"})
    st.plotly_chart(style(fig))

    if len(sems) > 1:
        s = f5.groupby(["semester_code", "course_dept_name"], as_index=False)[["enrollments", "passed"]].sum()
        s["pass_rate_pct"] = 100 * s.passed / s.enrollments
        fig = px.bar(s, x="course_dept_name", y="pass_rate_pct", color="semester_code", barmode="group",
                     color_discrete_sequence=SERIES, category_orders={"course_dept_name": DEPT_ORDER,
                                                                      "semester_code": sems},
                     title="Pass rate by department and semester (Q5)",
                     labels={"course_dept_name": "", "pass_rate_pct": "Pass rate %", "semester_code": "Semester"},
                     hover_data={"enrollments": True, "pass_rate_pct": ":.1f"})
        st.plotly_chart(style(fig))

    with st.expander("Table view (Q5, filtered)"):
        st.dataframe(f5, hide_index=True)

# =============================================================================================
else:  # At-Risk Students
    st.title("At-Risk Students")
    disclaimer()
    st.caption("Flag: real GPA < 1.5 **and** real Absences >= 20. Rank: per semester with RANK()/NTILE(10) "
               "over all students by risk score = 0.6 x (4 - semester GPA)/4 + 0.4 x semester absences / max "
               "(semester GPA and absences are derived).")
    students_in_scope = int(f1.students.sum())
    uniq = f6.drop_duplicates("student_key")
    kpi_row([
        ("At-risk students", f"{len(uniq):,}", None),
        ("Share of cohort", f"{100 * len(uniq) / max(students_in_scope, 1):.1f}%", "Of students in selected departments"),
        ("Avg GPA (at-risk)", f"{uniq.gpa.mean():.2f}", "Real GPA"),
        ("Avg absences (at-risk)", f"{uniq.absences.mean():.1f}", "Real absences in the school year"),
    ])

    c1, c2 = st.columns(2)
    by_dept = uniq.groupby("home_dept_name", as_index=False).size().rename(columns={"size": "students"})
    fig = px.bar(by_dept, y="home_dept_name", x="students", color="home_dept_name", orientation="h",
                 color_discrete_map=DEPT_COLORS, category_orders={"home_dept_name": DEPT_ORDER},
                 title="At-risk students by home department",
                 labels={"home_dept_name": "", "students": "Students"})
    c1.plotly_chart(style(fig, legend=False))

    dec = f6.groupby("risk_decile", as_index=False).size().rename(columns={"size": "rows"})
    fig = px.bar(dec, x="risk_decile", y="rows", color_discrete_sequence=[RISK],
                 title="At-risk students by NTILE(10) risk decile (1 = highest risk)",
                 labels={"risk_decile": "Risk decile", "rows": "Student-semesters"})
    fig.update_xaxes(dtick=1)
    c2.plotly_chart(style(fig, legend=False))

    fig = px.scatter(f6, x="semester_absences", y="semester_gpa", color_discrete_sequence=[RISK],
                     title="Semester GPA vs semester absences (at-risk students)",
                     labels={"semester_absences": "Absent sessions in semester (derived)",
                             "semester_gpa": "Semester GPA (derived)"},
                     hover_data={"student_key": True, "semester_code": True, "risk_rank": True})
    fig.update_traces(marker=dict(size=8, opacity=0.6, line=dict(width=1, color="white")))
    st.plotly_chart(style(fig, legend=False))

    st.subheader("Ranked list")
    top_n = st.slider("Show top N per semester", 10, 200, 25, step=5)
    ranked = (f6.sort_values(["semester_code", "risk_rank"]).groupby("semester_code").head(top_n))
    st.dataframe(
        ranked[["semester_code", "risk_rank", "risk_decile", "risk_score", "student_key", "home_dept_name",
                "gpa", "absences", "semester_gpa", "semester_absences", "avg_attendance_pct",
                "courses_failed", "tutoring", "parental_support"]],
        hide_index=True,
        column_config={"gpa": st.column_config.NumberColumn("GPA", format="%.2f"),
                       "risk_score": st.column_config.NumberColumn(format="%.3f")},
    )

st.sidebar.divider()
st.sidebar.caption("Hive DW: staging -> ORC star schema -> mart view -> 6 HiveQL queries.")

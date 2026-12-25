"""The seven sections behind the landing page. Each function is one page."""
import inspect
import random

import pandas as pd
import streamlit as st

import charts
import drawn
from shared import APP, HQL, PASSED, RESULTS, chunky, hive_code, mart, picture, result_shares, term_name, tip

TERMS = ["ALL", "2013B", "2013J", "2014B", "2014J"]
RULE = {"rule_active": 40, "rule_mark": 40, "rule_missed": 2}  # the at-risk limits used in Hive
WORDS = {
    "enrolment": "One student taking one course in one term. A student with two courses counts twice.",
    "pass rate": "Out of 100 enrolments, how many ended in Pass or Distinction.",
    "active": "The student opened the online course at least once in that week.",
    "engagement": "The share of course weeks in which the student was active. This project uses it in place of attendance.",
    "coursework": "Marks from assignments and quizzes during the course. The final exam is not included.",
    "at risk": "Active in under 40% of weeks, or a coursework mark under 40, or 2 or more missed assessments.",
    "TMA": "Tutor Marked Assignment: a tutor gives the mark.",
    "CMA": "Computer Marked Assignment: like an online quiz.",
}


# ---- pieces shared by the sections ---------------------------------------------------------------
def word(name: str, shown: str = "") -> str:
    return tip(shown or name, WORDS[name])


def two_lines(term: str) -> str:
    """2013B -> Feb / 2013, which stays readable under a narrow chart."""
    return f"{term_name(term)[:3]}\n{term[:4]}"


def banner(title: str, text: str, person: str, colour: str) -> None:
    st.html(f'<header class="banner {colour}"><div><h1>{chunky(title)}</h1><p>{text}</p></div>{picture(person)}</header>')


def stats(items: list[tuple[str, str, str]]) -> None:
    """Big numbers. Pointing at one shows what it means."""
    st.html('<div class="stats">' + "".join(
        f'<div class="stat" tabindex="0"><b>{value}</b><span>{label}</span><em>{meaning}</em></div>' for label, value, meaning in items) + "</div>")


def two_views(key: str, own: str, figure) -> None:
    """The same numbers twice: our own drawing and the Python chart."""
    ours, python = st.tabs(["Our drawing", "Python chart"], key=f"views-{key}")
    ours.html(own)
    with python.container(key=f"python-{key}"):
        st.pyplot(figure)


def chart_card(key: str, question: str, own: str, figure, shows: str, how: str, table: str, code: tuple, data: pd.DataFrame, picker=None) -> None:
    """One question with two charts, a summary, the code that made them and the numbers."""
    with st.container(key=f"card-{key}"):
        st.html(f"<h3>{question}</h3>")
        if picker:
            picker()
        two_views(key, own, figure)
        st.html(f'<p class="shows"><strong>What it shows</strong> {shows}</p>')
        with st.expander("See the code and what it does"):
            st.markdown(f"**In simple words:** {how}")
            hive, ours, python = st.tabs(["Hive makes the numbers", "Our drawing", "Python chart"])
            hive.code(hive_code(table), language="sql")
            ours.code(inspect.getsource(code[0]), language="python")
            python.code(inspect.getsource(code[1]), language="python")
        with st.expander("See the numbers as a table"):
            st.dataframe(data, hide_index=True)


def pick_term(key: str) -> str:
    return st.segmented_control("Term", TERMS, default="ALL", required=True, format_func=term_name, key=key)


# ---- 1 overview ----------------------------------------------------------------------------------
def overview() -> None:
    banner("THE BIG PICTURE", "Every course and every term on one page. Point at a number to see what it means.", "head", "honey")
    term = pick_term("overview_term")
    kpis = mart("mart_kpi_term").sort_values("term")
    now = kpis[kpis.term == term].iloc[0]
    stats([
        ("students", f"{now.students:,}", "Different people. Each one is counted once."),
        ("enrolments", f"{now.enrolments:,}", WORDS["enrolment"]),
        ("passed", f"{now.pass_rate:.1f}%", WORDS["pass rate"]),
        ("left early", f"{now.withdrawal_rate:.1f}%", "Out of 100 enrolments, how many students withdrew before the end."),
        ("average weeks active", f"{now.avg_engagement:.0f}%", WORDS["engagement"]),
        ("flagged at risk", f"{now.at_risk:,}", WORDS["at risk"]),
    ])

    terms = kpis[kpis.term != "ALL"]
    best, worst = terms.loc[terms.pass_rate.idxmax()], terms.loc[terms.pass_rate.idxmin()]
    chart_card(
        "terms", "How did each term end?", drawn.people_rows(terms.term.map(term_name), [result_shares(row) for row in terms.itertuples()]), charts.results_by_term(terms, terms.term.map(term_name)),
        f"{term_name(best.term)} had the best pass rate ({best.pass_rate:.1f}%) and {term_name(worst.term)} the lowest ({worst.pass_rate:.1f}%). "
        "Distinction and Pass together are the students who passed.",
        "Hive counts every result in each term and divides by all enrolments in that term.",
        "mart_kpi_term", (drawn.people_rows, charts.results_by_term), terms[["term", "enrolments", "pass_rate", "distinction_rate", "fail_rate", "withdrawal_rate"]])

    courses = mart("mart_course_term").query("term == @term").sort_values("pass_rate", ascending=False)
    top, low = courses.iloc[0], courses.iloc[-1]
    chart_card(
        "courses", "Which courses do students pass most?", drawn.race(courses.code_module, courses.pass_rate, now.pass_rate, "All courses"),
        charts.ranked_bars(courses.code_module, courses.pass_rate, now.pass_rate, "All courses"),
        f"Course {top.code_module} is highest at {top.pass_rate:.1f}% and {low.code_module} is lowest at {low.pass_rate:.1f}%. "
        "The course names are hidden in the dataset, so only their codes are known.",
        "Hive groups the enrolments by course and works out the pass rate of each group. Changing the term above changes the bars.",
        "mart_course_term", (drawn.race, charts.ranked_bars), courses[["code_module", "domain", "enrolments", "pass_rate", "withdrawal_rate", "avg_coursework"]])


# ---- 2 performance -------------------------------------------------------------------------------
BACKGROUNDS = {  # column: (name, meaning)
    "highest_education": ("Earlier education", "the highest level the student had finished before this course"),
    "imd_band": ("Area", "how well-off the student’s area is: 0-10% are the poorest areas and 90-100% the richest"),
    "age_band": ("Age", "the student’s age group"),
    "gender": ("Gender", "as recorded by the university"),
    "disability": ("Disability", "whether the student declared a disability"),
    "region": ("Region", "where the student lived"),
}
GROUP_NAMES = {"0-35": "Under 35", "55<=": "55 and over", "10-20": "10-20%", "Y": "Declared", "N": "Not declared", "F": "Female", "M": "Male",
               "Lower Than A Level": "Below A level", "A Level or Equivalent": "A level", "HE Qualification": "Higher education",
               "Post Graduate Qualification": "Postgraduate", "No Formal quals": "No qualifications"}
EDUCATION = ["No Formal quals", "Lower Than A Level", "A Level or Equivalent", "HE Qualification", "Post Graduate Qualification"]


def performance() -> None:
    banner("WHO DOES WELL?", "Compare results by course, by term and by the student’s background.", "teacher", "ink")
    courses = mart("mart_course_term")
    grid = courses[courses.term != "ALL"].pivot(index="code_module", columns="term", values="pass_rate")
    cells = grid.stack()
    (high_course, high_term), (low_course, low_term) = cells.idxmax(), cells.idxmin()
    chart_card(
        "map", "Is a course always hard, or only in some terms?", drawn.honeycomb(grid, [two_lines(t) for t in grid.columns]), charts.course_term_map(grid, [two_lines(t) for t in grid.columns]),
        f"The darker the cell, the more students passed. The best result is {high_course} in {term_name(high_term)} ({cells.max():.0f}%) "
        f"and the lowest is {low_course} in {term_name(low_term)} ({cells.min():.0f}%). An empty place means the course did not run.",
        "Hive works out one pass rate for each course and term. Python turns the rows into a grid.",
        "mart_course_term", (drawn.honeycomb, charts.course_term_map), grid.reset_index())

    with st.container(key="filters"):
        term = pick_term("performance_term")
        column = st.segmented_control("Compare by", list(BACKGROUNDS), default="highest_education", required=True,
                                      format_func=lambda c: BACKGROUNDS[c][0], key="background")
    groups = mart("mart_segment").query("term == @term and dimension == @column")
    if column == "highest_education":
        groups = groups.set_index("segment").reindex(EDUCATION).dropna(subset="enrolments").reset_index()
    elif column == "region":
        groups = groups.sort_values("pass_rate", ascending=False)
    average = mart("mart_kpi_term").set_index("term").pass_rate[term]
    known = groups[groups.segment != "Unknown"]
    top, low = known.loc[known.pass_rate.idxmax()], known.loc[known.pass_rate.idxmin()]
    chart_card(
        "background", f"Do results differ by {BACKGROUNDS[column][0].lower()}?", drawn.race(groups.segment.replace(GROUP_NAMES), groups.pass_rate, average, "Everyone"),
        charts.ranked_bars(groups.segment.replace(GROUP_NAMES), groups.pass_rate, average, "Everyone"),
        f"This compares {BACKGROUNDS[column][1]}. The highest group is {GROUP_NAMES.get(top.segment, top.segment)} ({top.pass_rate:.1f}%) and the lowest "
        f"is {GROUP_NAMES.get(low.segment, low.segment)} ({low.pass_rate:.1f}%). This is a difference between groups. It does not tell us the reason, and it says nothing about one person.",
        "Hive turns six background columns into rows, so one query can count all of them in a single pass.",
        "mart_segment", (drawn.race, charts.ranked_bars), groups[["segment", "enrolments", "pass_rate", "withdrawal_rate", "avg_engagement"]])

    areas = mart("mart_domain_term").query("term == @term").set_index("domain")
    stem, social = areas.loc["STEM"], areas.loc["Social Sciences"]
    st.html(f"""<div class="versus"><h3>Science or social science?</h3>
      <p><b>{stem.pass_rate:.1f}%</b>passed in science and technology courses (CCC, DDD, EEE, FFF)</p>
      <p><b>{social.pass_rate:.1f}%</b>passed in social science courses (AAA, BBB, GGG)</p>
      <p class="small">For {term_name(term).lower() if term == "ALL" else term_name(term)}. These two groups are called {tip("domains", "A domain is a subject area. The authors of the dataset published which course belongs to which.")}.</p></div>""")


# ---- 3 engagement --------------------------------------------------------------------------------
def engagement() -> None:
    banner("WHO KEEPS SHOWING UP?", f"An {word('active')} student opened the online course that week. Watch how a class slowly gets quieter.", "walker", "lime")
    with st.container(key="filters"):
        term = st.segmented_control("Term", TERMS[1:], default="2014J", required=True, format_func=term_name, key="engagement_term")
        weeks = mart("mart_engagement_weekly").query("term == @term").sort_values("week")
        courses = sorted(weeks.code_module.unique())
        chosen = st.segmented_control("Course", courses, default="BBB", required=True, key=f"engagement_course_{term}")
    mine = weeks[weeks.code_module == chosen].reset_index(drop=True)
    first = mine.iloc[0]
    under = mine[mine.active_pct < 50]
    half = f"Week {int(under.week.iloc[0]) + 1} was the first week with fewer than half active." if len(under) else "At least half the class stayed active every week."
    chart_card(
        "weeks", f"How many students of {chosen} were active each week?", drawn.week_flight(mine.active_pct.tolist(), "%", "of the class was active", half=50), charts.weekly_activity(weeks, chosen),
        f"In week 1, {first.active_pct:.0f}% of the class was active. {half} The last week has only a few days, so it looks low. The Python chart also compares it with the other courses.",
        "Hive changes each day into a week number, then counts the different students who clicked in that week and divides by everyone enrolled.",
        "mart_engagement_weekly", (drawn.week_flight, charts.weekly_activity), mine)

    kpi = mart("mart_kpi_term").set_index("term").loc[term]
    bands = mart("mart_engagement_bins").query("term == @term").sort_values("band")
    measure = {"Pass rate": ("pass_rate", "%"), "Average mark": ("avg_coursework", "")}
    choice = st.session_state.get("band_measure") or "Pass rate"
    column, unit = measure[choice]
    chart_card(
        "bands", "Do active students get better results?", drawn.jars(bands.band_label, bands[column], unit), charts.activity_bands(bands, column, f"{choice} (%)" if unit else choice),
        f"From the least active to the most active group, the {choice.lower()} goes from {bands[column].iloc[0]:.1f}{unit} to {bands[column].iloc[-1]:.1f}{unit}. "
        f"The {tip('correlation', 'A number from -1 to 1. Near 0 means no straight-line link, and near 1 means both rise together.')} between weeks active and coursework mark is "
        f"{kpi.engagement_score_corr:.2f}, a medium link. A student who left early could not be active later, so this is not proof of a cause.",
        "Hive puts every enrolment into one of 10 groups by weeks active. Then it finds the pass rate and the average mark of each group.",
        "mart_engagement_bins", (drawn.jars, charts.activity_bands), bands[["band_label", "enrolments", "pass_rate", "avg_coursework"]],
        picker=lambda: st.segmented_control("Show", list(measure), default="Pass rate", required=True, key="band_measure"))


# ---- 4 at risk -----------------------------------------------------------------------------------
def alarms(students: pd.DataFrame, active: int, mark: int, missed: int) -> tuple[pd.Series, dict[str, int]]:
    """Who the rule flags, and how that compares with what really happened."""
    flagged = (students.engagement_pct < active) | (students.coursework_avg < mark) | (students.missed >= missed)
    trouble = ~students.final_result.isin(PASSED)
    return flagged, {"right": int((flagged & trouble).sum()), "missed": int((~flagged & trouble).sum()),
                     "wrong": int((flagged & ~trouble).sum()), "calm": int((~flagged & ~trouble).sum())}


def flag_rule(active: int, mark: int, missed: int) -> str:
    return f"engagement_pct < {active} OR coalesce(coursework_avg < {mark}, false) OR missed >= {missed}"


@st.fragment
def try_the_rule(students: pd.DataFrame) -> None:
    for name, value in RULE.items():
        st.session_state.setdefault(name, value)
    with st.container(key="card-rule"):
        st.html("<h3>Change the rule and see what happens</h3><p>A student is flagged when at least one of these is true.</p>")
        one, two, three = st.columns(3, gap="large")
        active = one.slider("Active in fewer than this % of weeks", 0, 100, step=5, key="rule_active", help=WORDS["engagement"])
        mark = two.slider("Coursework mark below", 0, 100, step=5, key="rule_mark", help=WORDS["coursework"])
        missed = three.slider("Missed at least this many assessments", 1, 10, key="rule_missed", help="Only work that was due before the student left is counted.")
        flagged, count = alarms(students, active, mark, missed)
        total = int(flagged.sum())
        two_views("rule", drawn.flagged_people(count), charts.alarm_map(count))
        in_trouble = count["right"] + count["missed"]
        st.html('<div class="stats three">' + "".join(
            f'<div class="stat" tabindex="0"><b>{value}</b><span>{label}</span><em>{meaning}</em></div>' for value, label, meaning in [
                (f"{total:,}", "enrolments flagged", "Everyone the rule points at."),
                (f"{100 * count['right'] / total:.0f}%" if total else "–", "of flags were right", "Precision: of the flagged enrolments, how many really failed or left."),
                (f"{100 * count['right'] / in_trouble:.0f}%", "of failed or left were caught", "Recall: of everyone who failed or left, how many the rule flagged.")]) + "</div>")
        st.html('<p class="shows"><strong>What it shows</strong> A wider rule catches more of the students who fail or leave, but it also flags more who pass. '
                f"With these limits, {count['wrong']:,} enrolments that ended in a pass were flagged.</p>")
        st.button("Back to the project’s rule", on_click=lambda: st.session_state.update(RULE), disabled=(active, mark, missed) == tuple(RULE.values()))
        with st.expander("See the code and what it does"):
            st.markdown("**In simple words:** every enrolment is checked against the three limits. One “yes” is enough. This line changes with your sliders.")
            st.code(f"SELECT count(*) FROM mart_student_term\nWHERE {flag_rule(active, mark, missed)};", language="sql")
            st.code(inspect.getsource(alarms), language="python")


def why(row) -> str:
    reasons = [(row.flag_low_engagement, f"active in {row.engagement_pct:.0f}% of weeks"), (row.flag_low_score, f"mark {row.coursework_avg:.0f}"),
               (row.flag_missed, f"missed {row.missed}")]
    return ", ".join(text for on, text in reasons if on)


def at_risk() -> None:
    banner("WHO NEEDS HELP?", f"A student is {word('at risk')} when they are rarely active, have low marks or miss work.", "shrug", "coral")
    st.html(f"""<div class="careful plain"><div><h3>Read this first: it looks back, not forward.</h3>
      <p>The rule uses the whole course, and students who left stop being active. So it explains what happened, and part of its success comes by itself.
      To warn a teacher early, the same rule would have to use only the first few weeks.</p></div></div>""")
    students = mart("mart_student_term")
    try_the_rule(students)

    st.html(f'<h2>{chunky("FIND A STUDENT")}</h2>')
    with st.container(key="filters"):
        term = pick_term("risk_term")
        course = st.segmented_control("Course", ["All", *sorted(students.code_module.unique())], default="All", required=True, key="risk_course")
        result = st.segmented_control("How it ended", ["All", *RESULTS], default="All", required=True, key="risk_result")
    rows = students[students.is_at_risk]
    rows = rows[((rows.term == term) | (term == "ALL")) & ((rows.code_module == course) | (course == "All")) & ((rows.final_result == result) | (result == "All"))]
    rows = rows.sort_values(["engagement_pct", "id_student"])
    if rows.empty:
        st.info("No flagged student matches these choices. Try another term, course or result.")
        return
    shown = pd.DataFrame({"Student": rows.id_student.astype(str), "Course": rows.code_module, "Term": rows.term.map(term_name), "Why flagged": [why(r) for r in rows.itertuples()],
                          "Weeks active": rows.engagement_pct, "Coursework mark": rows.coursework_avg, "Missed": rows.missed, "Ended": rows.final_result})
    with st.container(key="card-list"):
        st.html(f"<h3>{len(rows):,} flagged enrolments</h3><p>These use the project’s own rule: 40% of weeks, mark 40, 2 missed. Copy a student number into the lookup page to see that student’s full story.</p>")
        st.dataframe(shown, hide_index=True, height=420, column_config={
            "Weeks active": st.column_config.ProgressColumn(format="%.0f%%", min_value=0, max_value=100),
            "Coursework mark": st.column_config.NumberColumn(format="%.0f", help="Empty means no marked coursework.")})
        st.download_button("Download this list (CSV)", shown.to_csv(index=False).encode("utf-8-sig"), f"at-risk-{term}.csv", "text/csv", on_click="ignore")
        with st.expander("See the code and what it does"):
            st.markdown("**In simple words:** Hive collects each student’s marks, missed work and active weeks into one row, then adds the flags at the end.")
            st.code(hive_code("mart_student_term"), language="sql")


# ---- 5 outcomes ----------------------------------------------------------------------------------
def with_labels(rows: pd.DataFrame) -> pd.DataFrame:
    """Name the assessments in the order they were due: TMA 1, TMA 2, CMA 1... The exam is just "Exam"."""
    rows = rows.sort_values(["due_day", "id_assessment"], na_position="last").reset_index(drop=True)
    number = " " + (rows.groupby("assessment_type").cumcount() + 1).astype(str)
    exams = rows.groupby("assessment_type").assessment_type.transform("size")
    return rows.assign(label=rows.assessment_type + number.where((rows.assessment_type != "Exam") | (exams > 1), ""))


def outcomes() -> None:
    banner("HOW DID EACH TEST GO?", f"Follow one course from its first assignment to its last. {word('TMA')} and {word('CMA')} are the two kinds of coursework.", "student", "white")
    everything = mart("mart_assessment_attainment")
    with st.container(key="filters"):
        course = st.segmented_control("Course", sorted(everything.code_module.unique()), default="DDD", required=True, key="outcome_course")
        terms = sorted(everything[everything.code_module == course].term.unique())
        term = st.segmented_control("Term", terms, default=terms[-1], required=True, format_func=term_name, key=f"outcome_term_{course}")
    rows = with_labels(everything.query("code_module == @course and term == @term"))
    marked = rows[rows.submitted > 0].assign(submitted_pct=lambda r: 100 * r.submitted / r.enrolled)
    first, last = marked.iloc[0], marked.iloc[-1]
    chart_card(
        "submitted", "How many students handed in their work?", drawn.jars(marked.label, marked.submitted_pct, "%"), charts.assessment_bars(marked, "submitted_pct", "Handed in (% of the class)"),
        f"{first.submitted_pct:.0f}% of the class got a mark for {first.label}, and {last.submitted_pct:.0f}% for {last.label}. "
        "Students who left cannot hand in later work, so the later ones are often lower. They are shown in the order the work was due.",
        "Hive joins every assessment with its scores and counts them. Python divides that by everyone enrolled in the course.",
        "mart_assessment_attainment", (drawn.jars, charts.assessment_bars), marked[["label", "due_day", "weight", "enrolled", "submitted", "avg_score"]])
    weakest = marked.loc[marked.attainment_pct.idxmin()]
    chart_card(
        "attained", "Of those who handed in, how many passed it?", drawn.jars(marked.label, marked.attainment_pct, "%", [f"level {n}" for n in marked.level]), charts.assessment_bars(marked, "attainment_pct", "Scored 40 or more (%)", [(1, 50), (2, 60), (3, 70)]),
        f"The hardest one was {weakest.label}: {weakest.attainment_pct:.0f}% scored 40 or more. Each one gets an {tip('attainment level', 'Level 3 means at least 70% of those who submitted scored 40 or more. Level 2 needs 60% and level 1 needs 50%.')}. "
        "Read both charts together, because students who left are not in this one.",
        "Hive counts the scores of 40 or more and divides by all scores for that assessment. Then it gives a level from 0 to 3.",
        "mart_assessment_attainment", (drawn.jars, charts.assessment_bars), marked[["label", "submitted", "avg_score", "attainment_pct", "level"]])
    unmarked = rows[rows.submitted == 0]
    if len(unmarked):
        st.html(f'<div class="careful plain"><div><h3>Where is {unmarked.label.iloc[0]}?</h3><p>The Open University did not publish marks for this one, so the project shows nothing instead of a zero.</p></div></div>')


# ---- 6 lookup ------------------------------------------------------------------------------------
@st.cache_data
def student_rows(name: str, student: int) -> pd.DataFrame:
    table = mart(name)
    return table[table.id_student == student]


def one_student() -> None:
    students = mart("mart_student_term")
    st.session_state.setdefault("student_id", 610234)  # left a course, tried it again and passed
    ask, luck = st.columns([3, 2], vertical_alignment="bottom")
    number = ask.number_input("Student number", min_value=1, step=1, format="%d", key="student_id", help="The numbers are made up by the dataset’s authors. They cannot lead to a real person.")
    luck.button("Pick any student", on_click=lambda: st.session_state.update(student_id=int(random.choice(students.id_student.values))))
    mine = student_rows("mart_student_term", number).sort_values("term")
    if mine.empty:
        st.warning("There is no student with this number. Check the digits, or press “Pick any student”.")
        return
    keys = [f"{r.code_module} {r.term}" for r in mine.itertuples()]
    chosen = st.segmented_control("Enrolment", keys, default=keys[-1], required=True, key=f"enrolment_{number}",
                                  format_func=lambda k: f"{k[:3]}, {term_name(k[4:])}") if len(keys) > 1 else keys[0]
    row = mine.iloc[keys.index(chosen)]
    face = {"Distinction": "distinction0", "Pass": "pass0", "Fail": "fail0", "Withdrawn": "withdrawn0"}[row.final_result]
    reason = f"Flagged at risk: {why(row)}." if row.is_at_risk else "Not flagged at risk."
    colour = RESULTS[row.final_result][0]
    st.html(f"""<div class="person {colour}">{picture(face)}<div><h3>Student {number}: {row.final_result}</h3>
      <p>Course {row.code_module}, {term_name(row.term)}. {GROUP_NAMES.get(row.highest_education, row.highest_education)}, {row.region}.</p><p><strong>{reason}</strong></p></div></div>""")
    stats([
        ("weeks active", f"{row.active_weeks} of {row.total_weeks}", WORDS["engagement"]),
        ("coursework mark", "–" if pd.isna(row.coursework_avg) else f"{row.coursework_avg:.0f}", WORDS["coursework"]),
        ("work handed in", f"{row.assessments_submitted} of {row.assessments_due}", "Only work that was due before the student left is counted."),
        ("clicks", f"{row.total_clicks:,}", "Every click on the online course pages during the course."),
    ])
    weeks = student_rows("mart_student_weekly", number).query("code_module == @row.code_module and term == @row.term")
    if weeks.empty:
        st.info("This student never opened the online course after it started, so there are no clicks to draw.")
    else:
        busiest = weeks.loc[weeks.clicks.idxmax()]
        chart_card("clicks", "When was this student active?", drawn.week_flight(weeks.set_index("week").clicks.reindex(range(row.total_weeks), fill_value=0).tolist(), "", "clicks"), charts.student_clicks(weeks, row.total_weeks),
                   f"The busiest week was week {busiest.week + 1} with {busiest.clicks:,} clicks. An empty place is a week without a visit.",
                   "Hive adds up one student’s clicks for each course week.", "mart_student_weekly", (drawn.week_flight, charts.student_clicks), weeks[["week", "clicks"]])
    scores = with_labels(student_rows("mart_student_assessment", number).query("code_module == @row.code_module and term == @row.term").dropna(subset="score"))
    if scores.empty:
        st.info("This student has no marked work in this course.")
    else:
        chart_card("scores", "What marks did they get?", drawn.report_cards(scores.label, scores.score), charts.student_scores(scores),
                   f"{int((scores.score >= 40).sum())} of {len(scores)} marks are 40 or more, which is the pass mark. Only work this student handed in is shown and numbered.",
                   "Hive joins the scores with the assessment they belong to.", "mart_student_assessment", (drawn.report_cards, charts.student_scores),
                   scores[["label", "due_day", "date_submitted", "weight", "score"]])


def one_course() -> None:
    table = mart("mart_course_term")
    code = st.segmented_control("Course", sorted(table.code_module.unique()), default="AAA", required=True, key="lookup_course")
    rows = table[table.code_module == code].sort_values("term")
    total, terms = rows[rows.term == "ALL"].iloc[0], rows[rows.term != "ALL"]
    length = mart("dim_offering").query("code_module == @code")
    stats([
        ("subject area", total.domain, "The authors of the dataset published which area each course belongs to."),
        ("enrolments", f"{total.enrolments:,}", WORDS["enrolment"]),
        ("passed", f"{total.pass_rate:.1f}%", WORDS["pass rate"]),
        ("weeks long", f"{length.total_weeks.min()}–{length.total_weeks.max()}" if length.total_weeks.nunique() > 1 else f"{length.total_weeks.iloc[0]}", "The length can differ a little between terms."),
    ])
    first, last = terms.iloc[0], terms.iloc[-1]
    move = last.pass_rate - first.pass_rate
    counts = terms[["distinction", "passed", "failed", "withdrawn"]].set_axis(list(RESULTS), axis=1)
    shares = (100 * counts.div(terms.enrolments, axis=0)).to_dict("records")
    chart_card("course", f"Did {code} change over time?", drawn.people_rows(terms.term.map(term_name), shares), charts.pass_and_leave(terms, terms.term.map(two_lines)),
               f"The pass rate went {'up' if move > 0 else 'down'} by {abs(move):.1f} points from {term_name(first.term)} to {term_name(last.term)}. "
               "The rest of the class finished the course but failed.",
               "Hive counts the passes and the early leavers of one course in each term.", "mart_course_term", (drawn.people_rows, charts.pass_and_leave),
               terms[["term", "enrolments", "pass_rate", "withdrawal_rate", "avg_coursework", "avg_engagement", "at_risk"]])


def lookup() -> None:
    banner("FOLLOW ONE STORY", "Pick one student or one course and see everything the warehouse knows.", "pointing", "violet")
    if st.segmented_control("Look up", ["A student", "A course"], default="A student", required=True, key="lookup_kind") == "A student":
        one_student()
    else:
        one_course()


# ---- 7 data and Hive -----------------------------------------------------------------------------
FILES = [
    ("studentInfo", "32,593", "Who took which course, their background and the final result."), ("studentVle", "10,655,280", "Clicks: one row for a student, a page and a day."),
    ("studentAssessment", "173,912", "The score for each piece of work."), ("studentRegistration", "32,593", "When a student joined and when they left."),
    ("assessments", "206", "Type, due day and weight of each assessment."), ("courses", "22", "Course code, term and length in days."),
]
LAYERS = {
    "10_staging.hql": ("Staging", "Points Hive at the 6 CSV files. Every column is read as text and nothing is changed."),
    "20_warehouse.hql": ("Star schema", "Gives every column its right type, turns “?” into empty, and builds 5 dimensions and 3 facts."),
    "30_marts.hql": ("Data marts", "Does the counting and saves the small answer tables that this app reads."),
    "90_checks.hql": ("Checks", "Compares row counts and totals between the layers. One wrong number fails the run."),
}
STAR = {
    "facts": [("fact_enrollment", "One row for each enrolment, with the final result."), ("fact_assessment_score", "One row for each score."),
              ("fact_vle_daily", "Clicks added up by student, course and day.")],
    "dimensions": [("dim_student", "Age group, region, education."), ("dim_course", "Course code and subject area."), ("dim_term", "Year and starting month."),
                   ("dim_offering", "One course in one term, and its length."), ("dim_assessment", "Type, due day and weight.")],
}


def questions() -> dict[str, list[tuple[str, str]]]:
    """questions.md: '##' starts a group, '###' a question, and the text below it is the answer."""
    groups = {}
    for group in (APP / "questions.md").read_text(encoding="utf-8").split("\n## ")[1:]:
        name, *items = group.split("\n### ")
        groups[name.strip()] = [tuple(part.strip() for part in item.split("\n", 1)) for item in items]
    return groups


def data_and_hive() -> None:
    banner("INSIDE THE HIVE", "The dataset, the tables, the code and the questions a teacher may ask.", "engineer", "honey")
    data, tables, checks, viva = st.tabs(["The dataset", "Tables and code", "Checks", "Likely questions"], key="hive_tab")
    with data:
        st.html(f"""<h3>Real students, hidden names</h3><p>The Open University in the UK published this data for research. It covers 7 courses in 4 terms, from 2013 and 2014.
          The names are removed, and the student numbers are made up.</p>
          <div class="files">{"".join(f'<article><b>{rows}</b><h4>{name}.csv</h4><p>{text}</p></article>' for name, rows, text in FILES)}</div>""")
        st.html(f"""<h3>Words used in this project</h3><dl class="words">{"".join(f"<div><dt>{k[0].upper() + k[1:]}</dt><dd>{v}</dd></div>" for k, v in WORDS.items())}</dl>
          <p>Source: <a href="https://analyse.kmi.open.ac.uk/open_dataset">Open University Learning Analytics Dataset</a> (Kuzilek, Hlosta and Zdrahal, 2017), CC BY 4.0.</p>""")
    with tables:
        block = lambda kind: "".join(f'<div class="{kind}" tabindex="0"><code>{n}</code><span>{t}</span></div>' for n, t in STAR[kind])  # noqa: E731
        st.html(f"""<h3>A star schema</h3><p>{tip("Facts", "Things that happened and can be counted, such as a score or a click.")} are in the middle.
          {tip("Dimensions", "Descriptions of who, what and when. Facts point to them.")} around them describe who, what and when.</p>
          <div class="star"><div>{block("dimensions")}</div><div>{block("facts")}</div></div>""")
        st.html("<h3>Read the real HiveQL</h3>")
        layer = st.segmented_control("Step", list(LAYERS), default="20_warehouse.hql", required=True, format_func=lambda f: LAYERS[f][0], key="layer")
        st.markdown(f"**In simple words:** {LAYERS[layer][1]}")
        with st.container(height=460, key="code-box"):
            st.code((HQL / layer).read_text(encoding="utf-8"), language="sql", line_numbers=True)
    with checks:
        result, run = mart("etl_checks"), mart("etl_runs").sort_values("finished_at").iloc[-1]
        good = result.passed.astype(str).str.lower() == "true"
        st.html(f"""<h3>{good.sum()} of {len(result)} checks passed</h3><p>The last full run ended with “{run.status}” and took {run.seconds // 60} minutes {run.seconds % 60} seconds on my computer.
          This app shows saved results of that run, because Hive is too heavy to run on a free website.</p>
          <ul class="checks">{"".join(f'<li><b>{"✓" if ok else "✗"}</b><span>{c.check_name[0].upper() + c.check_name[1:]}<small>found {c.observed:,}, expected {c.expected:,}</small></span></li>' for c, ok in zip(result.itertuples(), good))}</ul>""")
        with st.expander("See the code and what it does"):
            st.markdown("**In simple words:** each check asks Hive for two numbers that must be the same. VLE means Virtual Learning Environment, the online course website.")
            st.code((HQL / "90_checks.hql").read_text(encoding="utf-8"), language="sql")
    with viva:
        st.html("<h3>Questions you may be asked</h3><p>Open a question to see a short answer.</p>")
        for group, items in questions().items():
            st.html(f"<h4>{group}</h4>")
            for question, answer in items:
                with st.expander(question):
                    st.markdown(answer)

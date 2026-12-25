"""The landing page. Every number comes from data/marts, the result tables that Hive produced."""
import pandas as pd
import streamlit as st

from shared import RESULTS, chunky, drawing, hive_code, mart, picture, result_shares, share_out


# ---- the clue: weeks active against results ----------------------------------------------------
@st.fragment
def clue(bands: pd.DataFrame) -> None:
    with st.container(key="clue"):
        st.html(f'<div id="clue"></div><h2 class="reveal">{chunky("SHOW UP.")} {chunky("PASS.")}</h2>'
                '<p class="intro reveal">“Active” means the student opened the online course at least once in that week. '
                "Move the slider and watch what happens.</p>")
        left, right = st.columns([5, 7], gap="large", vertical_alignment="center")
        with right:
            label = st.select_slider("How many of the course weeks was the student active?", bands.band_label, value="40-50%")
            row = bands[bands.band_label == label].iloc[0]
            bars = "".join(
                f'<i class="{"on" if b.band == row.band else ""}" style="--h:{max(b.pass_rate, 1.5)}%" title="{b.band_label} of weeks: {b.pass_rate}% passed"></i>'
                for b in bands.itertuples())
            st.html(f"""<div class="answer"><p><strong>{row.pass_rate:.1f}%</strong> of them passed</p>
              <div class="bars" role="img" aria-label="Pass rate rises from {bands.pass_rate.iloc[0]}% to {bands.pass_rate.iloc[-1]}% as active weeks rise">{bars}</div>
              <div class="axis"><span>few weeks</span><span>every week</span></div>
              <p class="small">Based on {row.enrolments:,} enrolments that were active in {label} of the weeks. Average coursework mark: {row.avg_coursework:.0f} out of 100.</p></div>""")
        mood = min(int(row.pass_rate // 20), 4)
        words = ["I stopped logging in…", "I am falling behind.", "It could go either way.", "I think I’ve got this.", "Easy! See you next term."][mood]
        left.html(f'<div class="mood m{mood}"><p>{words}</p>{picture(f"mood{mood}", "Student whose face changes with the pass rate")}</div>')
        with st.expander("See the code and what it does"):
            st.markdown("**In simple words:** Hive puts every enrolment into one of 10 groups by how many weeks the student was active, "
                        "then counts how many in each group passed.")
            st.code(hive_code("mart_engagement_bins"), language="sql")
        st.html(f"""<div class="careful">{picture("shrug", "Student shrugging")}<div><h3>Careful: a pattern is not proof.</h3>
          <p>A student who leaves in week 5 cannot be active in week 20, so part of this gap appears by itself. Being active and passing
          go together, but this data can’t say that one causes the other.</p></div></div>""")


def landing() -> None:
    kpi = mart("mart_kpi_term").set_index("term").loc["ALL"]
    students, enrolments = int(kpi.students), int(kpi.enrolments)
    checks = mart("etl_checks").set_index("check_name")
    clicks = int(checks.observed["VLE clicks reconcile with staging"])
    scores = int(checks.observed["scores loaded = staging rows"])
    passed_checks = f"{int((checks.passed.astype(str).str.lower() == 'true').sum())} of {len(checks)}"
    bands = mart("mart_engagement_bins").query("term == 'ALL'").sort_values("band").reset_index(drop=True)
    people = share_out(result_shares(kpi), 100)

    # ---- hero ------------------------------------------------------------------------------------
    facts = "|".join([
        f"{people['Withdrawn']} of every 100 enrolments ended with the student leaving early.",
        f"Students clicked {clicks / 1e6:.1f} million times on their course pages.",
        f"I checked the data {len(checks)} ways. {passed_checks} checks passed!",
        "My name is Bizzy. Hive is the tool that stores all this data. Get it?",
    ])
    strip = "".join(f"<span>{t}</span><u></u>" for t in [
        f"{enrolments:,} enrolments", f"{scores:,} assessment scores", f"{clicks / 1e6:.1f} million clicks", "7 courses",
        "4 terms", f"{passed_checks} data checks passed", "built with Apache Hive", "shown with Python"])
    st.html(f"""
    <div class="hero" id="top">
      <nav><a class="logo" href="#top">{drawing("logo")}Student Performance</a>
        <a href="#students">The students</a><a href="#clue">The big clue</a><a href="#how">How it works</a><a href="#who">Who it helps</a><a href="#inside">What’s inside</a>
        <button type="button" class="btn pink small" data-press="tour-start">Take the tour</button></nav>
      <h1>{chunky("WHO PASSES?")}</h1>
      <p class="lead">We followed <strong>{students:,} real students</strong> through 7 online courses to see what separates a pass from a dropout. <a class="btn small" href="overview" data-press="go-overview">Open the project</a></p>
      <button class="motion" type="button" data-motion><small>Animations</small><span>off</span><span>on</span></button>
      <div class="scene">{drawing("bee")}<p class="bubble" data-facts="{facts}" aria-live="polite">Psst. Click me!</p></div>
    </div>
    <div class="strip" aria-hidden="true"><div>{strip * 2}</div></div>
    """)

    # ---- 100 students ------------------------------------------------------------------------------
    crowd = "".join(
        f'<img class="peep {r.lower()}" style="--i:{n}" src="app/static/{r.lower()}{n % 6}.webp" alt="">'
        for n, r in enumerate(r for r, count in people.items() for _ in range(count)))
    chips = "".join(
        f'<button type="button" class="chip {RESULTS[r][0]}" data-show="{r.lower()}" aria-pressed="false">'
        f"<b>{count}</b><span>{r}<small>{RESULTS[r][1]}</small></span></button>" for r, count in people.items())
    st.html(f"""
    <section class="wrap" id="students">
      <h2 class="reveal">{chunky("IF THE COURSE HAD 100 SEATS")}</h2>
      <p class="intro reveal">Each person below stands for 1 in every 100 enrolments. Point at a result, or tap it, to find its people.</p>
      <div class="chips reveal">{chips}</div>
      <div class="crowd" role="img" aria-label="{', '.join(f'{c} {r}' for r, c in people.items())} out of 100">{crowd}</div>
      <details class="note"><summary>What is an enrolment?</summary><p>One student taking one course in one term. A student who takes two courses counts twice,
        so {students:,} students made {enrolments:,} enrolments. The numbers above are rounded to whole people.
        The pass rate counts Distinction and Pass together: {kpi.pass_rate:.1f}%.</p></details>
    </section>
    """)


    clue(bands)

    # ---- how it works ------------------------------------------------------------------------------
    steps = [
        ("Collect", "6 raw files", "The Open University shares real, anonymous student records as CSV files. The biggest has 10.6 million rows.", "CSV: a plain table saved as text."),
        ("Load", "Staging tables", "Hive reads the files as they are. Nothing is changed yet, so we can always compare with the original.", "Staging: a waiting room for raw data."),
        ("Organise", "Star schema", "Facts such as scores and clicks sit in the middle. Students, courses and terms describe them from around.", "Star schema: 3 fact tables with 5 describing tables around them."),
        ("Summarise", "10 data marts", "Hive does the heavy counting once and saves small answer tables that open instantly.", "Data mart: a small table made to answer one kind of question."),
        ("Check", f"{passed_checks} passed", "Row counts and totals must match the raw files. If one check fails, the whole run fails.", "Data quality check: a test for data."),
    ]
    cards = "".join(
        f'<li class="step reveal" style="--i:{i}" tabindex="0"><em>{i + 1}</em><h3>{t}</h3><b>{s}</b><p>{d}</p><aside>{tip}</aside></li>'
        for i, (t, s, d, tip) in enumerate(steps))
    st.html(f"""
    <section class="dark" id="how"><div class="wrap">
      <h2 class="reveal">{chunky("FROM MESSY FILES TO HONEY")}</h2>
      <p class="intro reveal">A data warehouse is one tidy place for data from many files. Point at a card, or tap it, to learn its main word.</p>
      <div class="belt">{drawing("courier")}<ol>{cards}</ol></div>
    </div></section>
    """)

    # ---- who it helps ------------------------------------------------------------------------------
    helps = [
        ("student", "pinkish", "Student", "“Am I doing enough?”", "See how activity and marks go together."),
        ("teacher", "honey", "Teacher", "“Who needs my help first?”", "Find students at risk, with the reason."),
        ("head", "sky", "Head of department", "“Which course is struggling?”", "Compare pass rates by course and term."),
        ("engineer", "lime", "Data engineer", "“Can I trust these numbers?”", "Read the checks, the tables and the HiveQL."),
    ]
    st.html(f"""
    <section class="wrap" id="who">
      <h2 class="reveal">{chunky("ONE HIVE, FOUR QUESTIONS")}</h2>
      <div class="cast">{"".join(f'<article class="reveal" style="--i:{i}"><div class="{c}">{picture(p, who)}</div><h3>{who}</h3><q>{q.strip("“”")}</q><p>{a}</p></article>' for i, (p, c, who, q, a) in enumerate(helps))}</div>
    </section>
    """)

    # ---- what's inside -----------------------------------------------------------------------------
    inside = [
        ("overview", "Overview", "The whole picture in one screen.", "honey"), ("performance", "Performance", "Results by course, term and background.", "ink"),
        ("engagement", "Engagement", "How active each class was, week by week.", "lime"), ("at-risk", "At-risk students", "Who may need help, and why.", "coral"),
        ("outcomes", "Outcomes", "How each assessment went.", "white"), ("lookup", "Student and course lookup", "Follow one student or one course.", "violet"),
        ("hive", "Data and Hive", "Dataset, tables, code and likely viva questions.", "honey"),
    ]
    st.html(f"""
    <section class="wrap" id="inside">
      <h2 class="reveal">{chunky("WHAT’S INSIDE")}</h2>
      <div class="tiles">{"".join(f'<a class="reveal {c}" style="--i:{i}" href="{page}" data-press="go-{page}"><small>{i + 1:02d}</small><h3>{name}</h3><p>{d}</p></a>' for i, (page, name, d, c) in enumerate(inside))}
        <button type="button" class="reveal soon" style="--i:7" data-press="tour-start">{picture("pointing", "Student pointing up")}<p>Take the tour with Bizzy</p></button></div>
    </section>
    <footer>
      <div class="finale" aria-hidden="true">{chunky("YOU PASS!")}</div>
      <div class="line-up">{"".join(picture(p) for p in ["walker", "easing", "wheels", "finger", "sitter"])}</div>
      <div class="ribbon"><p>You reached the end. That is 100% of the page.</p><a class="btn pink" href="#top">Back to the top</a></div>
      <div class="credits"><p><strong>Data</strong> <a href="https://analyse.kmi.open.ac.uk/open_dataset">Open University Learning Analytics Dataset</a>, CC BY 4.0. Real students with identities removed.</p>
        <p><strong>People</strong> <a href="https://www.openpeeps.com/">Open Peeps</a> by Pablo Stanley, CC0, coloured for this project. Bizzy the bee is original.</p>
        <p><strong>Project</strong> by Abhishek. <a href="https://github.com/itsawesomeabhishek/student-performance-dwh">See the code on GitHub</a>.</p></div>
    </footer>
    """)

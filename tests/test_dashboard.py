"""Every page runs, and its numbers agree with the Hive result tables.   python -m unittest discover tests"""
import inspect
import re
import sys
import unittest
from pathlib import Path

import pandas as pd
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))
import sections  # noqa: E402
import shared  # noqa: E402
import tour  # noqa: E402

PAGES = ["overview", "performance", "engagement", "at_risk", "outcomes", "lookup", "data_and_hive"]


def html(page) -> str:
    return " ".join(e.proto.body for e in page.get("html"))


def section(name: str) -> AppTest:
    return AppTest.from_string(f"import sections; sections.{name}()", default_timeout=60).run()


def value_of(group, label: str) -> str:
    """The value behind a button's label, such as 2013B for "February 2013"."""
    for value in [*(f"{label[:3]} {term}" for term in sections.TERMS), *sections.TERMS, *sections.BACKGROUNDS, *sections.LAYERS, label]:
        try:
            if group.format_func(value) == label:
                return value
        except (KeyError, IndexError):
            pass
    raise ValueError(label)


class Landing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.page = AppTest.from_file(str(ROOT / "app/dashboard.py"), default_timeout=60).run()

    def test_runs_without_errors(self):
        self.assertFalse(self.page.exception)

    def test_exactly_100_people(self):
        self.assertEqual(len(re.findall(r'class="peep ', html(self.page))), 100)

    def test_slider_shows_the_hive_pass_rate(self):
        for band in shared.mart("mart_engagement_bins").query("term == 'ALL'").itertuples():
            self.page.select_slider[0].set_value(band.band_label).run()
            self.assertIn(f"<strong>{band.pass_rate:.1f}%</strong>", html(self.page))


class Sections(unittest.TestCase):
    def test_every_section_and_picture(self):
        for name in PAGES:
            with self.subTest(name):
                page = section(name)
                self.assertFalse(page.exception)
                for picture in set(re.findall(r"app/static/([\w.]+)", html(page))):
                    self.assertTrue((ROOT / "app/static" / picture).exists(), picture)

    def test_every_choice_works(self):
        """Press each option of each choice once, one at a time."""
        for name in PAGES:
            page = section(name)
            for key, options in [(g.key, g.options) for g in page.button_group]:
                for option in range(len(options)):
                    with self.subTest(section=name, choice=key, option=options[option]):
                        group = page.button_group(key=key)
                        group.set_value(value_of(group, options[option])).run()
                        self.assertFalse(page.exception)
                        page = section(name)  # some choices change the others

    def test_lookup_answers_an_unknown_student(self):
        page = section("lookup")
        page.number_input[0].set_value(1).run()
        self.assertFalse(page.exception)
        self.assertIn("no student", page.warning[0].value)


class Numbers(unittest.TestCase):
    def test_tables_agree_with_each_other(self):
        students, kpi = shared.mart("mart_student_term"), shared.mart("mart_kpi_term").set_index("term").loc["ALL"]
        self.assertEqual(len(students), kpi.enrolments)
        self.assertEqual(students.id_student.nunique(), kpi.students)
        self.assertAlmostEqual(100 * students.final_result.isin(shared.PASSED).mean(), kpi.pass_rate, delta=0.05)

    def test_python_rule_equals_the_hive_flag(self):
        students, kpi = shared.mart("mart_student_term"), shared.mart("mart_kpi_term").set_index("term").loc["ALL"]
        flagged, count = sections.alarms(students, *sections.RULE.values())
        pd.testing.assert_series_equal(flagged, students.is_at_risk, check_names=False)
        self.assertAlmostEqual(100 * count["right"] / flagged.sum(), kpi.at_risk_bad_outcome_pct, delta=0.05)
        self.assertEqual(sum(count.values()), len(students))

    def test_viva_answers_quote_the_real_numbers(self):
        text, kpi = shared.APP.joinpath("questions.md").read_text(encoding="utf-8"), shared.mart("mart_kpi_term").set_index("term").loc["ALL"]
        bands = shared.mart("mart_engagement_bins").query("term == 'ALL'").sort_values("band").pass_rate
        _, count = sections.alarms(shared.mart("mart_student_term"), *sections.RULE.values())
        recall = 100 * count["right"] / (count["right"] + count["missed"])
        for number in [f"{kpi.enrolments:,.0f}", f"{kpi.students:,.0f}", f"{kpi.at_risk:,.0f}", f"{kpi.pass_rate}%", f"{kpi.at_risk_bad_outcome_pct}%",
                       f"{bands.iloc[0]}%", f"{bands.iloc[-1]}%", f"{recall:.1f}%"]:
            self.assertIn(number, text)

    def test_shares_become_whole_people(self):
        for row in shared.mart("mart_kpi_term").itertuples():
            shares = shared.result_shares(row)
            people = shared.share_out(shares, 20)
            self.assertEqual(sum(people.values()), 20)
            self.assertTrue(all(abs(people[k] - shares[k] / 5) < 1 for k in people))

    def test_shown_hive_code_is_one_whole_statement(self):
        for table in ["mart_student_term", "mart_kpi_term", "mart_course_term", "mart_segment", "mart_engagement_weekly", "mart_engagement_bins",
                      "mart_assessment_attainment", "mart_student_assessment", "mart_student_weekly"]:
            code = shared.hive_code(table)
            self.assertIn(f"INSERT OVERWRITE TABLE {table}", code)
            self.assertEqual(code.count(";"), 1, table)


class Charts(unittest.TestCase):
    def test_python_charts_use_matplotlib(self):
        for name, draw in vars(sections.charts).items():
            if getattr(draw, "__module__", "") == "charts" and name != "new_chart":
                self.assertIn("return ax.figure", inspect.getsource(draw), name)
        self.assertNotIn("plotly", (ROOT / "requirements.txt").read_text())

    def test_heatmap_shows_every_course_result(self):
        grid = shared.mart("mart_course_term").query("term != 'ALL'").pivot(index="code_module", columns="term", values="pass_rate")
        figure = sections.charts.course_term_map(grid, list(grid.columns))
        self.assertEqual(len(figure.axes[0].texts), 22)  # one number for each course that ran


class Tour(unittest.TestCase):
    def test_tour_visits_every_page_in_order(self):
        self.assertEqual([step.title for step in tour.STEPS if not step.target], ["Hi, I am Bizzy!"])
        visited = list(dict.fromkeys(step.page for step in tour.STEPS))
        self.assertEqual(visited, ["home", "overview", "performance", "engagement", "at-risk", "outcomes", "lookup", "hive"])


if __name__ == "__main__":
    unittest.main()

"""Bizzy's guided tour. tour.js moves the spotlight to the part named in each step."""
from typing import NamedTuple

import streamlit as st

from shared import asset, drawing


class Step(NamedTuple):
    page: str
    target: str  # CSS selector of the part to point at; empty = a welcome card in the middle
    title: str
    words: str


STEPS = [
    Step("home", "", "Hi, I am Bizzy!", "Come with me and see who passes and who leaves early."),
    Step("home", ".chips", "Start with the results", "Out of 100 enrolments, 47 end in a pass. Point at a result to find its people."),
    Step("home", ".st-key-clue", "The big clue", "Move the slider. Students who are active in more weeks pass far more often."),
    Step("overview", ".stats", "The whole picture", "These are the main numbers. Point at one and it explains itself. Change the term above them to update the page."),
    Step("performance", ".st-key-card-map", "Compare the courses", "A darker cell means more students passed. Every question has two charts: our own drawing and the Python chart."),
    Step("engagement", ".st-key-card-weeks", "Watch a class get quieter", "Each column is one week. Pick another course above, or open the Python chart to compare all courses."),
    Step("at-risk", ".st-key-card-rule", "Try your own rule", "Move a limit and watch the flags change. A wider rule catches more students but makes more false alarms."),
    Step("outcomes", ".st-key-card-submitted", "Follow the tests", "See how many students handed in each piece of work. Students who left cannot hand in later ones."),
    Step("lookup", ".person", "Meet one student", "This student left course CCC, tried it again in the next term, and passed. Pick another student above."),
    Step("hive", ".st-key-hive_tab", "Look inside the Hive", "Here are the dataset, the tables, the HiveQL and the questions a teacher may ask. That is the tour!"),
]


def show_tour(number: int, pages: dict, here: str) -> None:
    step, last = STEPS[number], number == len(STEPS) - 1
    if step.page != here:  # the visitor opened another page, so the tour is over
        st.session_state.tour = None
        return
    dots = "".join(f"<i{' class=on' if i == number else ''}></i>" for i in range(len(STEPS)))
    with st.container(key="tour"):
        st.html(f"""<div class="tour" data-target="{step.target}"><div class="guide">{drawing("guide")}</div>
          <div role="status"><h3>{step.title}</h3><p>{step.words}</p></div>
          <div class="dots" role="img" aria-label="Stop {number + 1} of {len(STEPS)}">{dots}</div></div>""")
        with st.container(horizontal=True, horizontal_alignment="right", gap="small"):
            end = st.button("End tour", key="tour-end", type="tertiary")
            back = number > 0 and st.button("Back", key="tour-back")
            forward = st.button("Finish" if last else "Next" if number else "Start", key="tour-next", type="primary")
        st.html(f"<script>{asset('tour.js')}</script>", unsafe_allow_javascript=True)
    if end or (forward and last):
        st.session_state.tour = None
        st.rerun()
    if back or forward:
        st.session_state.tour = number + (1 if forward else -1)
        st.switch_page(pages[STEPS[st.session_state.tour].page])

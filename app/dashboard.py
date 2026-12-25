"""Student Performance Data Warehouse: the app that shows what Hive found.

    streamlit run app/dashboard.py

shared.py has the data and small helpers, landing.py the first page, sections.py the seven sections,
charts.py the Python charts and drawn.py our own drawn charts.
"""
import json

import streamlit as st

import sections
from landing import landing
from shared import asset, drawing
from tour import STEPS, show_tour

st.set_page_config(page_icon="🐝", layout="wide")

NAMES = {"overview": ("Overview", sections.overview), "performance": ("Performance", sections.performance), "engagement": ("Engagement", sections.engagement),
         "at-risk": ("At risk", sections.at_risk), "outcomes": ("Outcomes", sections.outcomes), "lookup": ("Lookup", sections.lookup), "hive": ("Data and Hive", sections.data_and_hive)}
PAGES = {"home": st.Page(landing, title="Who passes? Student performance warehouse", url_path="home", default=True)}
PAGES |= {path: st.Page(page, title=f"{name} | Student performance", url_path=path) for path, (name, page) in NAMES.items()}

current = st.navigation(list(PAGES.values()), position="hidden")
here = next(path for path, page in PAGES.items() if page == current)
st.html(f"<style>{asset('style.css')}.st-key-go-{here} a{{background:var(--honey)!important;border-color:var(--ink)!important}}</style>")

# The landing page has its own menu. There, this bar is hidden and only passes on the clicks.
with st.container(key="menu-hidden" if here == "home" else "menu", horizontal=True, vertical_alignment="center", gap="small"):
    st.html(f'<a class="logo" href="./" data-press="go-home" data-here="{here}">{drawing("logo")}<span>Student Performance</span></a>', width="content")
    for path, page in PAGES.items():
        with st.container(key=f"go-{path}", width="content"):
            st.page_link(page, label="Home" if path == "home" else NAMES[path][0])
    start_tour = st.button("Take the tour", key="tour-start", type="primary")

if start_tour:
    st.session_state.tour = 0
    st.switch_page(PAGES[STEPS[0].page])

if here == "home":
    current.run()
else:
    with st.container(key="page"):
        current.run()
        st.html('<button class="motion flat" type="button" data-motion><small>Animations</small><span>off</span><span>on</span></button>')

if st.session_state.get("tour") is not None:
    show_tour(st.session_state.tour, PAGES, here)

# st.html() drops a script that contains tags, so "<" is written as \u003c
drawings = json.dumps({name: asset(f"{name}.svg") for name in ("bee", "guide", "logo", "courier")}).replace("<", "\\u003c")
st.html(f"<script>window.drawings = {drawings};\n{asset('effects.js')}</script>", unsafe_allow_javascript=True)

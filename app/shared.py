"""Data and small HTML pieces that every page uses."""
import re
from pathlib import Path

import pandas as pd
import streamlit as st

APP = Path(__file__).resolve().parent
MARTS = APP.parent / "data" / "marts"
HQL = APP.parent / "warehouse" / "hql"
RESULTS = {  # result: (colour, meaning)
    "Distinction": ("violet", "passed with a top mark"),
    "Pass": ("lime", "passed the course"),
    "Fail": ("coral", "finished, but did not pass"),
    "Withdrawn": ("grey", "left before the end"),
}
PASSED = ["Pass", "Distinction"]


@st.cache_data
def mart(name: str) -> pd.DataFrame:
    """One result table that Hive produced."""
    if (MARTS / f"{name}.parquet").exists():
        return pd.read_parquet(MARTS / f"{name}.parquet")
    return pd.read_csv(MARTS / f"{name}.csv", keep_default_na=False, na_values=[""])


@st.cache_data
def hive_code(table: str) -> str:
    """The HiveQL statement that fills a result table, read from the real script."""
    script = (HQL / "30_marts.hql").read_text(encoding="utf-8")
    insert = re.search(rf"INSERT OVERWRITE TABLE {table}\b", script).start()
    return script[script.rfind(";\n", 0, insert) + 2:script.index(";", insert) + 1].strip()


def result_shares(row) -> dict[str, float]:
    """How many of 100 enrolments ended with each result."""
    return {"Distinction": row.distinction_rate, "Pass": row.pass_rate - row.distinction_rate, "Fail": row.fail_rate, "Withdrawn": row.withdrawal_rate}


def share_out(shares: dict[str, float], people: int) -> dict[str, int]:
    """Turn shares of 100 into whole people; the largest remainders take the spare places."""
    exact = pd.Series(shares, dtype=float) * people / 100
    whole = exact.astype(int)
    whole[(exact - whole).nlargest(people - whole.sum()).index] += 1
    return whole.to_dict()


def term_name(term: str) -> str:
    """2013B -> February 2013. B courses start in February and J courses in October."""
    return "All terms" if term == "ALL" else f"{'February' if term[-1] == 'B' else 'October'} {term[:4]}"


def asset(name: str) -> str:
    return (APP / "assets" / name).read_text(encoding="utf-8")


def picture(name: str, alt: str = "", css: str = "") -> str:
    return f'<img class="{css}" src="app/static/{name}.webp" alt="{alt}" loading="lazy">'


def drawing(name: str) -> str:
    """Empty place for an inline SVG. st.html() strips SVG, so effects.js fills it in."""
    return f'<span data-drawing="{name}"></span>'


def chunky(text: str) -> str:
    """Big heading with slightly uneven letters. Screen readers get the plain text."""
    tilt = [(-2, 0), (1.5, 3), (-1, -2), (2, 2), (-1.5, -3), (1, 1)]
    words, i = [], 0
    for word in text.split(" "):
        letters = ""
        for ch in word:
            turn, drop = tilt[i % len(tilt)]
            letters += f'<i style="--t:{turn}deg;--y:{drop}%">{ch}</i>'
            i += 1
        words.append(f"<b>{letters}</b>")
    return f'<span class="sr">{text}</span><span class="chunky" aria-hidden="true">{" ".join(words)}</span>'


def tip(word: str, meaning: str) -> str:
    """A word that explains itself when pointed at or tapped."""
    return f'<span class="tip" tabindex="0">{word}<em>{meaning}</em></span>'

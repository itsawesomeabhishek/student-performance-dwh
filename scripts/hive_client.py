"""Small shared helper for talking to HiveServer2 through PyHive."""
from __future__ import annotations

import os
import re
from pathlib import Path

import pandas as pd

HIVE_HOST = os.getenv("HIVE_HOST", "localhost")
HIVE_PORT = int(os.getenv("HIVE_PORT", "10000"))
HIVE_USER = os.getenv("HIVE_USER", "hive")
HIVE_DB = os.getenv("HIVE_DB", "student_dw")


def connect(database: str = HIVE_DB):
    from pyhive import hive  # imported lazily so the dashboard can run without Hive

    return hive.Connection(
        host=HIVE_HOST, port=HIVE_PORT, username=HIVE_USER, database=database, auth="NONE"
    )


def strip_sql(text: str) -> str:
    """Remove -- comments and the trailing semicolon so PyHive can execute the statement."""
    lines = [re.sub(r"--.*$", "", line) for line in text.splitlines()]
    return "\n".join(lines).strip().rstrip(";").strip()


def read_sql_file(path: str | Path) -> str:
    return strip_sql(Path(path).read_text(encoding="utf-8"))


def query_df(sql: str, conn=None) -> pd.DataFrame:
    own = conn is None
    conn = conn or connect()
    try:
        cur = conn.cursor()
        cur.execute(sql)
        cols = [d[0].split(".")[-1] for d in cur.description]
        return pd.DataFrame(cur.fetchall(), columns=cols)
    finally:
        if own:
            conn.close()

"""Copy the Hive result tables into data/marts, where the Streamlit app reads them.

The Hive containers must be running (docker compose up -d) and loaded (bash warehouse/run_etl.sh).

    python scripts/export_marts.py [output folder]
"""
import io
import subprocess
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SMALL = ["mart_kpi_term", "mart_course_term", "mart_domain_term", "mart_segment", "mart_engagement_weekly",
         "mart_engagement_bins", "mart_assessment_attainment", "etl_checks", "etl_runs", "dim_course", "dim_offering", "dim_term"]
LARGE = ["mart_student_term", "mart_student_assessment", "mart_student_weekly"]  # saved as Parquet, 578,251 rows at most


def read_table(name: str) -> pd.DataFrame:
    out = subprocess.run(
        ["docker", "compose", "exec", "-T", "hiveserver2", "beeline", "-u", "jdbc:hive2://localhost:10000", "--silent=true",
         "--outputformat=csv2", "--hiveconf", "hive.resultset.use.unique.column.names=false", "-e", f"SELECT * FROM dw.{name}"],
        cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    if out.returncode:
        raise SystemExit(f"Hive could not read {name}:\n{out.stderr[-800:]}")
    table = pd.read_csv(io.StringIO(out.stdout), keep_default_na=False, na_values=["", "NULL"])
    if table.empty:
        raise SystemExit(f"{name} is empty. Run warehouse/run_etl.sh first.")
    return table.sort_values(list(table.columns), ignore_index=True)  # Hive returns rows in any order


def main() -> None:
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "data" / "marts"
    tables = {name: read_table(name) for name in SMALL + LARGE}  # read everything first, so a failure changes no file
    target.mkdir(parents=True, exist_ok=True)
    for name, table in tables.items():
        if name in LARGE:
            table.to_parquet(target / f"{name}.parquet", index=False, compression="zstd")
        else:
            table.to_csv(target / f"{name}.csv", index=False)
        print(f"{name}: {len(table):,} rows")


if __name__ == "__main__":
    main()

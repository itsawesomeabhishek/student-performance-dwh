"""Run every hive/queries/q*.hql through HiveServer2 (PyHive) and export results to outputs/*.csv.

Also exports the data-quality report (student_dw.dq_report) to outputs/dq_report.csv.
"""
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from hive_client import connect, query_df, read_sql_file  # noqa: E402

QUERY_DIR = ROOT / "hive" / "queries"
OUT_DIR = ROOT / "outputs"


def main() -> None:
    OUT_DIR.mkdir(exist_ok=True)
    conn = connect()
    failures = 0
    try:
        jobs = [(p.stem, read_sql_file(p)) for p in sorted(QUERY_DIR.glob("q*.hql"))]
        jobs.append(("dq_report", "SELECT check_name, table_name, check_type, failed_rows, status, run_ts "
                                  "FROM dq_report ORDER BY check_type, check_name"))
        for name, sql in jobs:
            t0 = time.time()
            df = query_df(sql, conn)
            df.to_csv(OUT_DIR / f"{name}.csv", index=False)
            status = "OK " if len(df) else "EMPTY"
            failures += len(df) == 0
            print(f"  [{status}] {name:<36} {len(df):>5} rows  {time.time() - t0:5.1f}s -> outputs/{name}.csv")
    finally:
        conn.close()
    if failures:
        sys.exit(f"{failures} query result(s) were empty")


if __name__ == "__main__":
    main()

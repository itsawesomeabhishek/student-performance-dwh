"""Project acceptance tests. Prints a short PASS/FAIL summary; exit code 1 on any failure.

    1. staging row count = 2,392 (stg_students in Hive)
    2. no orphan keys in fact_enrollment (student / course / semester)
    3. all 6 queries exported rows to outputs/*.csv
    4. every data-quality check in dq_report passed
    5. the Streamlit dashboard starts and answers its health check
"""
from __future__ import annotations

import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from hive_client import connect, query_df  # noqa: E402

results: list[tuple[str, bool, str]] = []


def check(name: str, fn) -> None:
    try:
        ok, detail = fn()
    except Exception as exc:  # noqa: BLE001
        ok, detail = False, f"error: {exc}"
    results.append((name, ok, detail))


def staging_count():
    n = int(query_df("SELECT COUNT(*) AS n FROM stg_students").iloc[0, 0])
    return n == 2392, f"stg_students = {n:,} rows (expected 2,392)"


def no_orphans():
    sql = """
    SELECT SUM(IF(s.student_key IS NULL, 1, 0)) AS orphan_students,
           SUM(IF(c.course_key IS NULL, 1, 0))  AS orphan_courses,
           SUM(IF(m.semester_key IS NULL, 1, 0)) AS orphan_semesters,
           COUNT(*) AS fact_rows
    FROM fact_enrollment f
    LEFT JOIN dim_student s  ON f.student_key = s.student_key
    LEFT JOIN dim_course c   ON f.course_key = c.course_key
    LEFT JOIN dim_semester m ON f.semester_key = m.semester_key"""
    r = query_df(sql).iloc[0]
    orphans = int(r.orphan_students) + int(r.orphan_courses) + int(r.orphan_semesters)
    return orphans == 0, (f"{int(r.fact_rows):,} fact rows; orphans student/course/semester = "
                          f"{int(r.orphan_students)}/{int(r.orphan_courses)}/{int(r.orphan_semesters)}")


def queries_export():
    files = sorted((ROOT / "outputs").glob("q*.csv"))
    counts = {f.stem.split("_")[0]: sum(1 for _ in f.open(encoding="utf-8")) - 1 for f in files}
    ok = len(counts) == 6 and all(v > 0 for v in counts.values())
    return ok, ", ".join(f"{k}={v}" for k, v in counts.items()) + f"  ({len(counts)}/6 files)"


def dq_all_pass():
    dq = query_df("SELECT check_name, status FROM dq_report")
    failed = dq[dq.status != "PASS"].check_name.tolist()
    return not failed and len(dq) > 0, f"{len(dq) - len(failed)}/{len(dq)} checks PASS" + (
        f"; failed: {failed}" if failed else "")


def dashboard_starts():
    port = 8599
    proc = subprocess.Popen(
        [sys.executable, "-m", "streamlit", "run", str(ROOT / "app" / "dashboard.py"),
         "--server.headless", "true", "--server.port", str(port)],
        cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    try:
        for _ in range(60):
            time.sleep(1)
            try:
                with urllib.request.urlopen(f"http://localhost:{port}/_stcore/health", timeout=2) as r:
                    if r.read().decode().strip() == "ok":
                        return True, f"health check ok on port {port}"
            except OSError:
                continue
        return False, "no health response within 60s"
    finally:
        proc.terminate()


def main() -> None:
    conn = connect()  # fail fast with a clear message if HiveServer2 is down
    conn.close()
    check("Staging row count = 2,392", staging_count)
    check("No orphan keys in fact_enrollment", no_orphans)
    check("All 6 queries export rows", queries_export)
    check("Data-quality checks pass", dq_all_pass)
    check("Dashboard starts", dashboard_starts)

    width = max(len(n) for n, _, _ in results)
    print("\n================ TEST SUMMARY ================")
    for name, ok, detail in results:
        print(f"  [{'PASS' if ok else 'FAIL'}] {name:<{width}}  {detail}")
    passed = sum(ok for _, ok, _ in results)
    print(f"  {passed}/{len(results)} passed")
    print("==============================================")
    sys.exit(0 if passed == len(results) else 1)


if __name__ == "__main__":
    main()

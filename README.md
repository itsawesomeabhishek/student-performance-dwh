# University-Wide Student Academic Performance Data Warehouse

This project is a Hive data warehouse for **student performance, attendance and course outcomes**. Data flows through four layers: staging, an ORC star schema, a mart view, and six HiveQL analyses. A 4-page **Streamlit + Plotly** dashboard sits on top of the query outputs.

**GitHub:** https://github.com/itsawesomeabhishek/student-performance-dwh  
**Live dashboard (Streamlit Community Cloud):** https://abhishek-student-performance-dwh.streamlit.app

> The cloud deployment has no HiveServer2, so it serves the query results that `make load` exported to `outputs/*.csv` (the dashboard's CSV fallback). Run locally with `make up && make dashboard` to query Hive live.

> **Derived-data note.** The source dataset (Kaggle *Student Performance*, 2,392 students) has only student-level fields: GPA, GradeClass, Absences, study time, tutoring, parental support and demographics. It has **no departments, courses, semesters or per-course attendance**.
>
> `scripts/enrich_data.py` generates those fields with a fixed seed (42). It keeps them consistent with the real data:
> - each student's credit-weighted course grades average back to the real GPA (max error 0.01);
> - per-course absences add up exactly to the real Absences;
> - letter grades use the real GradeClass cut-offs.
>
> Every generated field is labelled **DERIVED** in the code, in the [data dictionary](docs/data_dictionary.md) and on the dashboard. Treat department, course and semester results as illustrative.

## Stack

| Layer | Technology |
|---|---|
| Warehouse | Apache Hive (HiveServer2 with an embedded Derby metastore), HiveQL, ORC, partitioning |
| Runtime | Native Hive, no Docker: `scripts/hive_local.py` starts HiveServer2 from an existing Hive/Hadoop install with a project-local config (local filesystem + local MapReduce) |
| Python | 3.11: PyHive (pure-SASL), pandas, Plotly, Streamlit |
| Build | GNU make, Git/GitHub |

> **Hive version.** The brief targeted Hive 4.x in Docker. Docker Desktop needs WSL, which isn't installed on the development PC, so the project runs natively on the installed **Hive 3.1.3** (Hadoop 3.2.4, Java 8). The HiveQL avoids version-specific features, but it has only been run and tested on 3.1.3.

## Architecture

```mermaid
flowchart LR
    A["Kaggle CSV<br/>2,392 students (REAL)"] --> B["scripts/enrich_data.py<br/>seed 42"]
    B --> C["data/staging/*/*.csv<br/>students + DERIVED depts,<br/>courses, semesters, enrollments"]
    C --> D["01_staging.hql<br/>external TEXTFILE tables"]
    D --> E["02_warehouse.hql<br/>ORC star schema<br/>fact partitioned by semester"]
    E --> F["03_marts.hql<br/>mart_student_course_performance (view)"]
    E --> Q["04_dq_checks.hql<br/>dq_report"]
    F --> G["hive/queries/q1..q6.hql"]
    G -->|PyHive| H["outputs/*.csv"]
    G -->|PyHive, live| I["Streamlit dashboard<br/>app/dashboard.py"]
    H -->|fallback| I
    Q --> I
    subgraph HS2["HiveServer2 :10000 (embedded metastore)"]
      D
      E
      F
      Q
      G
    end
```

## Star schema

```mermaid
erDiagram
    DIM_STUDENT ||--o{ FACT_ENROLLMENT : "student_key"
    DIM_COURSE  ||--o{ FACT_ENROLLMENT : "course_key"
    DIM_SEMESTER ||--o{ FACT_ENROLLMENT : "semester_key (partition)"
    DIM_STUDENT {
        int student_key PK
        string gender
        string ethnicity
        double study_time_weekly
        int absences
        string tutoring
        string parental_support
        double gpa
        int grade_class
        int home_dept_key "derived"
    }
    DIM_COURSE {
        int course_key PK "derived"
        string course_code
        string course_name
        int credits
        int dept_key
        string dept_name
    }
    DIM_SEMESTER {
        int semester_key PK "derived"
        string semester_code
        string term
        date start_date
    }
    FACT_ENROLLMENT {
        bigint enrollment_id PK
        int student_key FK
        int course_key FK
        double grade_points "derived"
        string letter_grade "derived"
        int passed "derived"
        int sessions_absent "derived"
        double attendance_pct "derived"
        int semester_key "partition"
    }
```

- **Grain of the fact table:** one student in one course in one semester (16,825 rows; 8,4xx per partition).
- **Partitioning:** `fact_enrollment` is `PARTITIONED BY (semester_key)` and loaded with dynamic partitioning (`semester_key=1`, `semester_key=2`).
- **Storage:** all dimensions and the fact table are `STORED AS ORC`, and the fact table uses SNAPPY compression.
- **Mart:** `mart_student_course_performance` is a view that flattens the star schema and adds absence and study-time bands. Every query and the dashboard read from it.

## Project layout

```
app/dashboard.py              Streamlit dashboard (4 pages)
data/raw/                     original Kaggle CSV (REAL)
data/staging/<table>/         CSVs read by the staging external tables
docs/data_dictionary.md       every table/column with REAL / DERIVED / CALC origin
hive/01_staging.hql           external tables
hive/02_warehouse.hql         ORC star schema + partitioned fact
hive/03_marts.hql             mart view
hive/04_dq_checks.hql         data-quality checks -> dq_report
hive/queries/q1..q6*.hql      the six analyses
hive_local/conf/              project-local Hive/Hadoop config (embedded Derby, local FS, local MR)
outputs/*.csv                 exported query results (+ dq_report.csv)
scripts/enrich_data.py        derived-data generator (seed 42)
scripts/hive_local.py         start/stop HiveServer2, run beeline
scripts/run_queries.py        run q1..q6 via PyHive -> outputs/
tests/run_tests.py            acceptance tests + summary
Makefile
```

## Setup

**Prerequisites:**
- Java 8
- Apache Hive 3.1.x (or 4.x) and Hadoop 3.x binaries. On Windows you also need `winutils.exe` and `hadoop.dll` in `%HADOOP_HOME%\bin`.
- Python 3.11
- GNU make (`winget install ezwinports.make`)

1. Point the launcher at your installs. These are the defaults shown; skip this step if yours match.
   ```powershell
   $env:JAVA_HOME   = "C:\Java\jdk1.8.0_501"
   $env:HADOOP_HOME = "C:\hadoopsetup\hadoop-3.2.4"
   $env:HIVE_HOME   = "C:\hive\apache-hive-3.1.3-bin.tar\apache-hive-3.1.3-bin"
   ```
2. Build and run everything:
   ```powershell
   make up
   make load
   ```
   - `make up` creates `.venv` (Python 3.11), installs `requirements.txt`, starts HiveServer2 on `localhost:10000`, and waits until it answers.
   - `make load` runs, in order: `enrich_data.py`, then `01_staging` → `02_warehouse` → `03_marts` → `04_dq_checks` through beeline, then the six queries through PyHive into `outputs/`.
3. Test, then open the dashboard:
   ```powershell
   make test
   make dashboard
   ```
   The dashboard runs at http://localhost:8501.
4. Stop Hive with `make down`. `make clean` also wipes the metastore and warehouse.

The Hive config keeps all state in `hive_local/`. It does not touch an existing HDFS, YARN or Derby setup.

> **Windows notes:**
> - Map-joins are disabled (`hive.auto.convert.join=false`). Hive builds their hash table in a child JVM through the bash `hadoop` script, which can't run natively on Windows.
> - The launcher runs `winutils chmod 777` on the scratch directories, because HiveServer2 refuses to start if they aren't writable.

## Queries (`hive/queries/`, results in `outputs/`)

| # | File | Question | Hive features |
|---|---|---|---|
| 1 | `q1_gpa_gradeclass_by_demographics` | GPA and GradeClass distribution by gender and ethnicity | DISTINCT subquery, conditional aggregation |
| 2 | `q2_absences_vs_gpa` | GPA, % F and attendance by absence band (0–4 … 25–29) | CASE banding in the mart, nested GROUP BY |
| 3 | `q3_study_time_vs_gpa` | GPA by weekly study-time band | Banding, AVG/percentages |
| 4 | `q4_tutoring_parental_support` | Tutoring × parental support effect on GPA | Multi-key GROUP BY, ordered CASE |
| 5 | `q5_department_course_pass_rates` | Pass rate, grade mix and attendance per course, department and semester | Aggregation over the partitioned fact |
| 6 | `q6_at_risk_students` | At-risk students: GPA < 1.5 **and** Absences ≥ 20, ranked per semester | CTEs, `RANK()` and `NTILE(10)` window functions, windowed `MAX()` |

**Q6 risk score:** `0.6 × (4 − semester GPA)/4 + 0.4 × semester absences / max semester absences`.
- It is computed over **all** students in each semester, so `RANK` and the decile place each at-risk student within the whole cohort.
- Semester GPA and semester absences are derived fields.

**Headline results** (all students):
- **Absences:** GPA falls from **3.16** (0–4 absences) to **0.69** (25–29). The correlation between absences and GPA is r = −0.92.
- **Study time:** GPA rises from **1.69** (< 5 h/week) to **2.11** (15–20 h). The correlation is r = 0.18.
- **Tutoring:** tutored students average **2.11** vs **1.82** for untutored students.
- **Parental support:** GPA rises from **1.76** (Low) to **2.19** (Very High).
- **At risk:** 691 students (29 %) meet the at-risk flag.
- Course and department pass rates (40–55 %) come from derived data.

## Data quality (`hive/04_dq_checks.hql` → `student_dw.dq_report`)

There are 15 checks:
- **Nulls:** key and core attributes, fact keys
- **Ranges:** GPA within 0–4 in staging and dim_student; grade_points within 0–4
- **Duplicates:** StudentID, student_key, enrollment_id
- **Orphans:** fact → each of the three dimensions
- **Reconciliation:** staging has 2,392 rows; derived absences sum to the real Absences

All 15 currently PASS. The dashboard Overview page shows the report.

## Dashboard (`app/dashboard.py`)

The sidebar has the page picker, a data-source switch and two filters (**department** and **semester**). The derived-data disclaimer appears on every page.

The data source switch has two options:
- **Hive:** runs the six query files live over PyHive, three sessions in parallel. The first load takes about a minute; results are cached for an hour.
- **CSV:** reads `outputs/*.csv`. The dashboard also falls back to this automatically if HiveServer2 can't be reached.

| Page | Content |
|---|---|
| Overview | KPIs (students, average GPA, course pass rate, at-risk count); GPA by ethnicity × gender; GradeClass mix by ethnicity; DQ report |
| Attendance & Performance | GPA and % F by absence band; GPA by study time; GPA by parental support × tutoring |
| Course Outcomes | Pass rate by department and by course; grade mix per course; department × semester pass rates; table view |
| At-Risk Students | KPIs; at-risk count by department and by NTILE decile; semester GPA vs absences; top-N ranked list |

How the filters apply:
- **Department:** filters by home department for student-level metrics and by course department for course metrics.
- **Semester:** applies to Course Outcomes and At-Risk Students. GPA and Absences are yearly, student-level values, so the semester filter doesn't apply to them.

## Tests (`make test`)

```
================ TEST SUMMARY ================
  [PASS] Staging row count = 2,392          stg_students = 2,392 rows (expected 2,392)
  [PASS] No orphan keys in fact_enrollment  16,825 fact rows; orphans student/course/semester = 0/0/0
  [PASS] All 6 queries export rows          q1=32, q2=24, q3=16, q4=40, q5=24, q6=1382  (6/6 files)
  [PASS] Data-quality checks pass           15/15 checks PASS
  [PASS] Dashboard starts                   health check ok on port 8599
  5/5 passed
==============================================
```

## How to demo (viva)

1. `make up`, then `make load`. Show beeline building the staging tables, the ORC star schema and the two `semester_key` partitions. End on the DQ table: 15/15 PASS.
2. Open `hive/02_warehouse.hql` and `03_marts.hql` to explain the grain, `PARTITIONED BY (semester_key)`, ORC storage and the mart view. Then show `q6_at_risk_students.hql` (RANK / NTILE).
3. `make test`: staging has 2,392 rows, there are no orphan keys, all 6 queries export rows, and the dashboard starts.
4. `make dashboard`. Walk through Overview → Attendance & Performance (GPA drops from 3.2 to 0.7 as absences rise), then Course Outcomes. Use the department and semester filters.
5. Finish on At-Risk Students with the ranked list. Point out the derived-data disclaimer, and switch the data source to CSV to show the fallback.

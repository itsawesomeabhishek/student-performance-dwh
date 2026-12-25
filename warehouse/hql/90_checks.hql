-- Data-quality checks after every run. run_etl.sh fails the run if any check has passed = false.
USE dw;

CREATE TABLE IF NOT EXISTS etl_checks (check_name STRING, observed BIGINT, expected BIGINT, passed BOOLEAN)
STORED AS ORC;

INSERT OVERWRITE TABLE etl_checks
SELECT check_name, observed, expected, observed = expected FROM (
  SELECT 'enrolments loaded = staging rows' AS check_name,
         (SELECT count(*) FROM fact_enrollment) AS observed,
         (SELECT count(*) FROM stg_student_info) AS expected
  UNION ALL
  SELECT 'enrolments without a student',
         (SELECT count(*) FROM fact_enrollment e LEFT JOIN dim_student s ON s.id_student = e.id_student
          WHERE s.id_student IS NULL), 0
  UNION ALL
  SELECT 'scores without an assessment',
         (SELECT count(*) FROM fact_assessment_score f LEFT JOIN dim_assessment a ON a.id_assessment = f.id_assessment
          WHERE a.id_assessment IS NULL), 0
  UNION ALL
  SELECT 'scores loaded = staging rows',
         (SELECT count(*) FROM fact_assessment_score), (SELECT count(*) FROM stg_student_assessment)
  UNION ALL
  SELECT 'scores outside 0-100',
         (SELECT count(*) FROM fact_assessment_score WHERE score < 0 OR score > 100), 0
  UNION ALL
  SELECT 'VLE clicks reconcile with staging',
         (SELECT sum(clicks) FROM fact_vle_daily), (SELECT sum(CAST(sum_click AS BIGINT)) FROM stg_student_vle)
  UNION ALL
  SELECT 'student mart covers every enrolment',
         (SELECT count(*) FROM mart_student_term), (SELECT count(*) FROM fact_enrollment)
  UNION ALL
  SELECT 'course mart reconciles with enrolments',
         (SELECT sum(enrolments) FROM mart_course_term WHERE term = 'ALL'), (SELECT count(*) FROM fact_enrollment)
  UNION ALL
  SELECT 'KPI mart reconciles with enrolments',
         (SELECT enrolments FROM mart_kpi_term WHERE term = 'ALL'), (SELECT count(*) FROM fact_enrollment)
) c;

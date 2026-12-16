-- =====================================================================
-- 04_dq_checks.hql : data-quality checks written to student_dw.dq_report
--   nulls, GPA in [0,4], duplicate IDs, orphan keys, reconciliation
-- =====================================================================
USE student_dw;

DROP TABLE IF EXISTS dq_report;
CREATE TABLE dq_report (
  run_ts       STRING,
  check_name   STRING,
  table_name   STRING,
  check_type   STRING,
  failed_rows  BIGINT,
  status       STRING
)
STORED AS ORC;

INSERT OVERWRITE TABLE dq_report
SELECT CAST(current_timestamp() AS STRING), check_name, table_name, check_type, failed_rows,
       IF(failed_rows = 0, 'PASS', 'FAIL')
FROM (
  -- ---------- nulls ----------
  SELECT 'null_student_id' AS check_name, 'stg_students' AS table_name, 'null' AS check_type,
         SUM(IF(StudentID IS NULL, 1, 0)) AS failed_rows FROM stg_students
  UNION ALL
  SELECT 'null_gpa', 'stg_students', 'null', SUM(IF(GPA IS NULL, 1, 0)) FROM stg_students
  UNION ALL
  SELECT 'null_core_attributes', 'stg_students', 'null',
         SUM(IF(Age IS NULL OR Gender IS NULL OR Ethnicity IS NULL OR Absences IS NULL
                OR StudyTimeWeekly IS NULL OR GradeClass IS NULL, 1, 0)) FROM stg_students
  UNION ALL
  SELECT 'null_fact_keys', 'fact_enrollment', 'null',
         SUM(IF(student_key IS NULL OR course_key IS NULL OR semester_key IS NULL, 1, 0))
  FROM fact_enrollment
  -- ---------- ranges ----------
  UNION ALL
  SELECT 'gpa_between_0_and_4', 'stg_students', 'range',
         SUM(IF(GPA < 0 OR GPA > 4, 1, 0)) FROM stg_students
  UNION ALL
  SELECT 'gpa_between_0_and_4', 'dim_student', 'range',
         SUM(IF(gpa < 0 OR gpa > 4, 1, 0)) FROM dim_student
  UNION ALL
  SELECT 'grade_points_between_0_and_4', 'fact_enrollment', 'range',
         SUM(IF(grade_points < 0 OR grade_points > 4, 1, 0)) FROM fact_enrollment
  -- ---------- duplicates ----------
  UNION ALL
  SELECT 'duplicate_student_id', 'stg_students', 'duplicate', COUNT(*)
  FROM (SELECT StudentID FROM stg_students GROUP BY StudentID HAVING COUNT(*) > 1) d1
  UNION ALL
  SELECT 'duplicate_student_key', 'dim_student', 'duplicate', COUNT(*)
  FROM (SELECT student_key FROM dim_student GROUP BY student_key HAVING COUNT(*) > 1) d2
  UNION ALL
  SELECT 'duplicate_enrollment_id', 'fact_enrollment', 'duplicate', COUNT(*)
  FROM (SELECT enrollment_id FROM fact_enrollment GROUP BY enrollment_id HAVING COUNT(*) > 1) d3
  -- ---------- referential integrity ----------
  UNION ALL
  SELECT 'orphan_student_key', 'fact_enrollment', 'orphan', COUNT(*)
  FROM fact_enrollment f LEFT JOIN dim_student s ON f.student_key = s.student_key
  WHERE s.student_key IS NULL
  UNION ALL
  SELECT 'orphan_course_key', 'fact_enrollment', 'orphan', COUNT(*)
  FROM fact_enrollment f LEFT JOIN dim_course c ON f.course_key = c.course_key
  WHERE c.course_key IS NULL
  UNION ALL
  SELECT 'orphan_semester_key', 'fact_enrollment', 'orphan', COUNT(*)
  FROM fact_enrollment f LEFT JOIN dim_semester m ON f.semester_key = m.semester_key
  WHERE m.semester_key IS NULL
  -- ---------- reconciliation ----------
  UNION ALL
  SELECT 'staging_row_count_is_2392', 'stg_students', 'count', ABS(COUNT(*) - 2392) FROM stg_students
  UNION ALL
  SELECT 'derived_absences_sum_to_real', 'fact_enrollment', 'reconciliation', COUNT(*)
  FROM (SELECT f.student_key, SUM(f.sessions_absent) AS absent, MAX(s.absences) AS real_absences
        FROM fact_enrollment f JOIN dim_student s ON f.student_key = s.student_key
        GROUP BY f.student_key) r
  WHERE r.absent <> r.real_absences
) checks;

SELECT check_name, table_name, check_type, failed_rows, status
FROM dq_report ORDER BY check_type, check_name;

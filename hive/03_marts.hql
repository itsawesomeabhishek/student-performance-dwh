-- =====================================================================
-- 03_marts.hql : one denormalised mart view used by the 6 queries and the dashboard
-- grain = one enrollment (student x course x semester)
-- =====================================================================
USE student_dw;

DROP VIEW IF EXISTS mart_student_course_performance;
CREATE VIEW mart_student_course_performance
COMMENT 'Flattened star schema for analytics; course/department/semester/attendance fields are DERIVED'
AS
SELECT
  -- semester (derived)
  f.semester_key,
  sem.semester_code,
  sem.term,
  sem.academic_year,
  -- course + department (derived)
  c.course_key,
  c.course_code,
  c.course_name,
  c.course_level,
  c.dept_key          AS course_dept_key,
  c.dept_code         AS course_dept_code,
  c.dept_name         AS course_dept_name,
  -- student (real attributes, derived home department)
  s.student_key,
  s.age,
  s.gender,
  s.ethnicity,
  s.parental_education,
  s.study_time_weekly,
  s.absences,
  s.tutoring,
  s.parental_support,
  s.gpa,
  s.grade_class,
  s.grade_letter,
  hd.dept_name        AS home_dept_name,
  CASE WHEN s.absences < 5  THEN '00-04'
       WHEN s.absences < 10 THEN '05-09'
       WHEN s.absences < 15 THEN '10-14'
       WHEN s.absences < 20 THEN '15-19'
       WHEN s.absences < 25 THEN '20-24'
       ELSE '25-29' END AS absence_band,
  CASE WHEN s.study_time_weekly < 5  THEN '00-05 h'
       WHEN s.study_time_weekly < 10 THEN '05-10 h'
       WHEN s.study_time_weekly < 15 THEN '10-15 h'
       ELSE '15-20 h' END AS study_band,
  -- enrollment measures (derived)
  f.enrollment_id,
  f.credits,
  f.grade_points,
  f.letter_grade,
  f.passed,
  f.sessions_held,
  f.sessions_absent,
  f.attendance_pct
FROM fact_enrollment f
JOIN dim_student  s   ON f.student_key  = s.student_key
JOIN dim_course   c   ON f.course_key   = c.course_key
JOIN dim_semester sem ON f.semester_key = sem.semester_key
LEFT JOIN (SELECT DISTINCT dept_key, dept_name FROM dim_course) hd
       ON s.home_dept_key = hd.dept_key;

SELECT COUNT(*) AS mart_rows FROM mart_student_course_performance;

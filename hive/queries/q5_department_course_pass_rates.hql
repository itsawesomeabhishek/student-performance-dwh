-- Q5. Department and course pass rates per semester
-- Course, department, semester, grade and attendance are all DERIVED (see scripts/enrich_data.py).
SELECT
  semester_code,
  course_dept_name,
  course_code,
  course_name,
  COUNT(*)                                   AS enrollments,
  SUM(passed)                                AS passed,
  ROUND(100 * AVG(passed), 2)                AS pass_rate_pct,
  ROUND(AVG(grade_points), 3)                AS avg_grade_points,
  ROUND(AVG(attendance_pct), 2)              AS avg_attendance_pct,
  SUM(IF(letter_grade = 'A', 1, 0))          AS grade_a,
  SUM(IF(letter_grade = 'B', 1, 0))          AS grade_b,
  SUM(IF(letter_grade = 'C', 1, 0))          AS grade_c,
  SUM(IF(letter_grade = 'D', 1, 0))          AS grade_d,
  SUM(IF(letter_grade = 'F', 1, 0))          AS grade_f
FROM mart_student_course_performance
GROUP BY semester_code, course_dept_name, course_code, course_name
ORDER BY semester_code, course_dept_name, course_code;

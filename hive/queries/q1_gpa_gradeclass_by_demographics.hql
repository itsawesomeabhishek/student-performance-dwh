-- Q1. GPA and GradeClass distribution by gender and ethnicity
-- Student-level (one row per student via DISTINCT); home_dept_name is DERIVED and kept for the dashboard filter.
SELECT
  home_dept_name,
  gender,
  ethnicity,
  COUNT(*)                                   AS students,
  ROUND(AVG(gpa), 3)                         AS avg_gpa,
  ROUND(MIN(gpa), 3)                         AS min_gpa,
  ROUND(MAX(gpa), 3)                         AS max_gpa,
  SUM(IF(grade_letter = 'A', 1, 0))          AS grade_a,
  SUM(IF(grade_letter = 'B', 1, 0))          AS grade_b,
  SUM(IF(grade_letter = 'C', 1, 0))          AS grade_c,
  SUM(IF(grade_letter = 'D', 1, 0))          AS grade_d,
  SUM(IF(grade_letter = 'F', 1, 0))          AS grade_f
FROM (
  SELECT DISTINCT student_key, home_dept_name, gender, ethnicity, gpa, grade_letter
  FROM mart_student_course_performance
) s
GROUP BY home_dept_name, gender, ethnicity
ORDER BY home_dept_name, gender, ethnicity;

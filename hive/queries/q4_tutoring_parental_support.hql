-- Q4. Effect of tutoring and parental support on GPA (REAL fields; home_dept_name DERIVED)
SELECT
  home_dept_name,
  tutoring,
  parental_support,
  CASE parental_support WHEN 'None' THEN 0 WHEN 'Low' THEN 1 WHEN 'Moderate' THEN 2
                        WHEN 'High' THEN 3 ELSE 4 END        AS support_level,
  COUNT(*)                                                   AS students,
  ROUND(AVG(gpa), 3)                                         AS avg_gpa,
  ROUND(100 * AVG(IF(gpa >= 2.0, 1, 0)), 2)                  AS pct_gpa_2_plus,
  ROUND(100 * AVG(IF(grade_letter IN ('A', 'B'), 1, 0)), 2)  AS pct_grade_ab
FROM (
  SELECT DISTINCT student_key, home_dept_name, tutoring, parental_support, gpa, grade_letter
  FROM mart_student_course_performance
) s
GROUP BY home_dept_name, tutoring, parental_support
ORDER BY home_dept_name, tutoring, support_level;

-- Q3. Weekly study time vs GPA by study-time band (REAL fields; home_dept_name DERIVED)
SELECT
  home_dept_name,
  study_band,
  COUNT(*)                                        AS students,
  ROUND(AVG(study_time_weekly), 2)                AS avg_study_hours,
  ROUND(AVG(gpa), 3)                              AS avg_gpa,
  ROUND(100 * AVG(IF(grade_letter IN ('A', 'B'), 1, 0)), 2) AS pct_grade_ab,
  ROUND(100 * AVG(IF(grade_letter = 'F', 1, 0)), 2) AS pct_grade_f
FROM (
  SELECT DISTINCT student_key, home_dept_name, study_band, study_time_weekly, gpa, grade_letter
  FROM mart_student_course_performance
) s
GROUP BY home_dept_name, study_band
ORDER BY home_dept_name, study_band;

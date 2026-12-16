-- Q2. Absences vs GPA by absence band
-- absences / gpa are REAL; avg_attendance_pct comes from DERIVED per-course attendance.
SELECT
  home_dept_name,
  absence_band,
  COUNT(*)                                        AS students,
  ROUND(AVG(gpa), 3)                              AS avg_gpa,
  ROUND(AVG(absences), 2)                         AS avg_absences,
  ROUND(100 * AVG(IF(grade_letter = 'F', 1, 0)), 2) AS pct_grade_f,
  ROUND(100 * AVG(IF(grade_letter IN ('A', 'B'), 1, 0)), 2) AS pct_grade_ab,
  ROUND(AVG(avg_attendance_pct), 2)               AS avg_attendance_pct
FROM (
  SELECT student_key, home_dept_name, absence_band, absences, gpa, grade_letter,
         AVG(attendance_pct) AS avg_attendance_pct
  FROM mart_student_course_performance
  GROUP BY student_key, home_dept_name, absence_band, absences, gpa, grade_letter
) s
GROUP BY home_dept_name, absence_band
ORDER BY home_dept_name, absence_band;

-- Q6. At-risk students: low GPA AND high absences, ranked with RANK() and NTILE()
-- Flag (REAL data): GPA < 1.5 and Absences >= 20 (roughly bottom GPA quartile x top absence quartile).
-- Ranking (per semester, over ALL students):
--   risk_score = 0.6 * (4 - semester_gpa) / 4 + 0.4 * semester_absences / max semester_absences
--   using the DERIVED semester GPA (credit-weighted course grade points) and semester absences.
WITH per_semester AS (
  SELECT
    semester_code, student_key, home_dept_name, gender, tutoring, parental_support,
    gpa, absences,
    ROUND(SUM(grade_points * credits) / SUM(credits), 2)  AS semester_gpa,
    SUM(sessions_absent)                                  AS semester_absences,
    SUM(sessions_held)                                    AS semester_sessions,
    ROUND(AVG(attendance_pct), 2)                         AS avg_attendance_pct,
    COUNT(*)                                              AS courses_taken,
    SUM(1 - passed)                                       AS courses_failed
  FROM mart_student_course_performance
  GROUP BY semester_code, student_key, home_dept_name, gender, tutoring, parental_support, gpa, absences
),
scored AS (
  SELECT
    semester_code, student_key, home_dept_name, gender, tutoring, parental_support,
    gpa, absences, semester_gpa, semester_absences, avg_attendance_pct, courses_taken, courses_failed,
    ROUND(0.6 * (4 - semester_gpa) / 4
          + 0.4 * semester_absences / MAX(semester_absences) OVER (PARTITION BY semester_code), 4) AS risk_score
  FROM per_semester
),
ranked AS (
  SELECT
    semester_code, student_key, home_dept_name, gender, tutoring, parental_support,
    gpa, absences, semester_gpa, semester_absences, avg_attendance_pct, courses_taken, courses_failed,
    risk_score,
    RANK()    OVER (PARTITION BY semester_code ORDER BY risk_score DESC) AS risk_rank,
    NTILE(10) OVER (PARTITION BY semester_code ORDER BY risk_score DESC) AS risk_decile
  FROM scored
)
SELECT
  semester_code, risk_rank, risk_decile, risk_score, student_key, home_dept_name, gender,
  tutoring, parental_support, gpa, absences, semester_gpa, semester_absences,
  avg_attendance_pct, courses_taken, courses_failed
FROM ranked
WHERE gpa < 1.5 AND absences >= 20
ORDER BY semester_code, risk_rank;

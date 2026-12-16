-- =====================================================================
-- 02_warehouse.hql : star schema stored as ORC
--   dim_student, dim_course (with department), dim_semester,
--   fact_enrollment partitioned by semester_key
-- =====================================================================
USE student_dw;
SET hive.exec.dynamic.partition=true;
SET hive.exec.dynamic.partition.mode=nonstrict;

-- ---------------------------------------------------------------------
-- dim_student : one row per student; codes decoded to labels
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS dim_student;
CREATE TABLE dim_student (
  student_key           INT     COMMENT 'StudentID (real)',
  age                   INT,
  gender                STRING,
  ethnicity             STRING,
  parental_education    STRING,
  study_time_weekly     DOUBLE,
  absences              INT     COMMENT 'absences in the school year (real)',
  tutoring              STRING,
  parental_support      STRING,
  extracurricular       INT,
  sports                INT,
  music                 INT,
  volunteering          INT,
  gpa                   DOUBLE,
  grade_class           INT,
  grade_letter          STRING,
  home_dept_key         INT     COMMENT 'DERIVED home department'
)
STORED AS ORC
TBLPROPERTIES ('orc.compress'='SNAPPY');

INSERT OVERWRITE TABLE dim_student
SELECT
  s.StudentID,
  s.Age,
  CASE s.Gender WHEN 0 THEN 'Male' WHEN 1 THEN 'Female' ELSE 'Unknown' END,
  CASE s.Ethnicity WHEN 0 THEN 'Caucasian' WHEN 1 THEN 'African American'
                   WHEN 2 THEN 'Asian' WHEN 3 THEN 'Other' ELSE 'Unknown' END,
  CASE s.ParentalEducation WHEN 0 THEN 'None' WHEN 1 THEN 'High School'
                           WHEN 2 THEN 'Some College' WHEN 3 THEN 'Bachelor''s'
                           WHEN 4 THEN 'Higher' ELSE 'Unknown' END,
  s.StudyTimeWeekly,
  s.Absences,
  CASE s.Tutoring WHEN 1 THEN 'Yes' ELSE 'No' END,
  CASE s.ParentalSupport WHEN 0 THEN 'None' WHEN 1 THEN 'Low' WHEN 2 THEN 'Moderate'
                         WHEN 3 THEN 'High' WHEN 4 THEN 'Very High' ELSE 'Unknown' END,
  s.Extracurricular, s.Sports, s.Music, s.Volunteering,
  s.GPA,
  CAST(s.GradeClass AS INT),
  CASE CAST(s.GradeClass AS INT) WHEN 0 THEN 'A' WHEN 1 THEN 'B' WHEN 2 THEN 'C'
                                 WHEN 3 THEN 'D' ELSE 'F' END,
  h.home_dept_id
FROM stg_students s
LEFT JOIN stg_student_home_dept h ON s.StudentID = h.student_id;

-- ---------------------------------------------------------------------
-- dim_course : course with its department folded in (DERIVED)
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS dim_course;
CREATE TABLE dim_course (
  course_key             INT,
  course_code            STRING,
  course_name            STRING,
  course_level           INT,
  credits                INT,
  sessions_per_semester  INT,
  dept_key               INT,
  dept_code              STRING,
  dept_name              STRING
)
COMMENT 'DERIVED'
STORED AS ORC;

INSERT OVERWRITE TABLE dim_course
SELECT c.course_id, c.course_code, c.course_name,
       CAST(substr(c.course_code, 3, 1) AS INT) * 100,
       c.credits, c.sessions_per_semester,
       d.dept_id, d.dept_code, d.dept_name
FROM stg_courses c
JOIN stg_departments d ON c.dept_id = d.dept_id;

-- ---------------------------------------------------------------------
-- dim_semester (DERIVED)
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS dim_semester;
CREATE TABLE dim_semester (
  semester_key   INT,
  semester_code  STRING,
  academic_year  STRING,
  term           STRING,
  start_date     DATE,
  end_date       DATE
)
COMMENT 'DERIVED'
STORED AS ORC;

INSERT OVERWRITE TABLE dim_semester
SELECT semester_id, semester_code, academic_year, term,
       CAST(start_date AS DATE), CAST(end_date AS DATE)
FROM stg_semesters;

-- ---------------------------------------------------------------------
-- fact_enrollment : grain = one student in one course in one semester
-- partitioned by semester_key (dynamic partitioning)
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS fact_enrollment;
CREATE TABLE fact_enrollment (
  enrollment_id    BIGINT,
  student_key      INT,
  course_key       INT,
  credits          INT,
  grade_points     DOUBLE  COMMENT 'DERIVED',
  letter_grade     STRING  COMMENT 'DERIVED',
  passed           INT     COMMENT 'DERIVED, 1 if grade_points >= 2.0',
  sessions_held    INT     COMMENT 'DERIVED',
  sessions_absent  INT     COMMENT 'DERIVED, sums to real Absences per student',
  attendance_pct   DOUBLE  COMMENT 'DERIVED'
)
PARTITIONED BY (semester_key INT)
STORED AS ORC
TBLPROPERTIES ('orc.compress'='SNAPPY');

INSERT OVERWRITE TABLE fact_enrollment PARTITION (semester_key)
SELECT e.enrollment_id, e.student_id, e.course_id, c.credits,
       e.grade_points, e.letter_grade, e.passed,
       e.sessions_held, e.sessions_absent, e.attendance_pct,
       e.semester_id AS semester_key
FROM stg_enrollments e
JOIN stg_courses c ON e.course_id = c.course_id;

SHOW PARTITIONS fact_enrollment;
SELECT semester_key, COUNT(*) AS enrollments FROM fact_enrollment GROUP BY semester_key;

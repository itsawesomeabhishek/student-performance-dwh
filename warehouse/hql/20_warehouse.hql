-- Warehouse: typed star schema in ORC. Facts are partitioned by term (OULAD "presentation", e.g. 2014J).
-- Every load is INSERT OVERWRITE, so re-running gives identical tables.
USE dw;
SET hive.exec.dynamic.partition.mode=nonstrict;

-- Course = OULAD module. Domain per the OULAD paper (Kuzilek et al., 2017): AAA, BBB, GGG are Social Sciences.
CREATE TABLE IF NOT EXISTS dim_course (code_module STRING, domain STRING) STORED AS ORC;
INSERT OVERWRITE TABLE dim_course
SELECT DISTINCT code_module,
       CASE WHEN code_module IN ('AAA', 'BBB', 'GGG') THEN 'Social Sciences' ELSE 'STEM' END
FROM stg_courses;

-- Term = presentation: year + B (February start) or J (October start).
CREATE TABLE IF NOT EXISTS dim_term (term STRING, year INT, start_month STRING) STORED AS ORC;
INSERT OVERWRITE TABLE dim_term
SELECT DISTINCT code_presentation,
       CAST(substr(code_presentation, 1, 4) AS INT),
       CASE substr(code_presentation, 5, 1) WHEN 'B' THEN 'February' ELSE 'October' END
FROM stg_courses;

-- One course run (module x term) and its length in days.
CREATE TABLE IF NOT EXISTS dim_offering (code_module STRING, term STRING, length_days INT, total_weeks INT)
STORED AS ORC;
INSERT OVERWRITE TABLE dim_offering
SELECT code_module, code_presentation, CAST(module_presentation_length AS INT),
       CAST(ceil(CAST(module_presentation_length AS INT) / 7.0) AS INT)
FROM stg_courses;

-- A student can appear in several enrolments; demographics come from their latest one.
CREATE TABLE IF NOT EXISTS dim_student (
  id_student INT, gender STRING, region STRING, highest_education STRING,
  imd_band STRING, age_band STRING, disability STRING) STORED AS ORC;
INSERT OVERWRITE TABLE dim_student
SELECT id_student, gender, region, highest_education, imd_band, age_band, disability
FROM (
  SELECT CAST(id_student AS INT) AS id_student, gender, region, highest_education,
         CASE WHEN imd_band IN ('?', '') THEN 'Unknown' ELSE imd_band END AS imd_band,
         age_band, disability,
         row_number() OVER (PARTITION BY id_student ORDER BY code_presentation DESC, code_module) AS rn
  FROM stg_student_info
) latest
WHERE rn = 1;

CREATE TABLE IF NOT EXISTS dim_assessment (
  id_assessment INT, code_module STRING, term STRING, assessment_type STRING,
  due_day INT, weight DOUBLE) STORED AS ORC;
INSERT OVERWRITE TABLE dim_assessment
SELECT CAST(id_assessment AS INT), code_module, code_presentation, assessment_type,
       CAST(nullif(due_date, '?') AS INT), CAST(weight AS DOUBLE)
FROM stg_assessments;

CREATE TABLE IF NOT EXISTS fact_enrollment (
  id_student INT, code_module STRING, studied_credits INT, num_prev_attempts INT,
  date_registration INT, date_unregistration INT, final_result STRING)
PARTITIONED BY (term STRING) STORED AS ORC;
INSERT OVERWRITE TABLE fact_enrollment PARTITION (term)
SELECT CAST(si.id_student AS INT), si.code_module, CAST(si.studied_credits AS INT),
       CAST(si.num_of_prev_attempts AS INT),
       CAST(nullif(sr.date_registration, '?') AS INT), CAST(nullif(sr.date_unregistration, '?') AS INT),
       si.final_result, si.code_presentation
FROM stg_student_info si
LEFT JOIN stg_student_registration sr
  ON sr.id_student = si.id_student AND sr.code_module = si.code_module
 AND sr.code_presentation = si.code_presentation;

CREATE TABLE IF NOT EXISTS fact_assessment_score (
  id_student INT, id_assessment INT, code_module STRING, date_submitted INT,
  is_banked INT, score DOUBLE)
PARTITIONED BY (term STRING) STORED AS ORC;
INSERT OVERWRITE TABLE fact_assessment_score PARTITION (term)
SELECT CAST(s.id_student AS INT), CAST(s.id_assessment AS INT), a.code_module,
       CAST(s.date_submitted AS INT), CAST(s.is_banked AS INT),
       CAST(nullif(s.score, '?') AS DOUBLE), a.code_presentation
FROM stg_student_assessment s
JOIN stg_assessments a ON a.id_assessment = s.id_assessment;

-- 10.6M click rows (one per student x resource x day) rolled up to one row per student x course x day.
-- Day is relative to the course start; negative days are pre-course activity.
CREATE TABLE IF NOT EXISTS fact_vle_daily (id_student INT, code_module STRING, day INT, clicks INT)
PARTITIONED BY (term STRING) STORED AS ORC;
INSERT OVERWRITE TABLE fact_vle_daily PARTITION (term)
SELECT CAST(id_student AS INT), code_module, CAST(day AS INT), CAST(SUM(CAST(sum_click AS INT)) AS INT),
       code_presentation
FROM stg_student_vle
GROUP BY id_student, code_module, code_presentation, day;

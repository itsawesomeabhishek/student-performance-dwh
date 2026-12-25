-- Marts: small result tables. The app reads only these (exported by scripts/export_marts.py), never the facts.
-- Business rules (how the project's terms map onto OULAD):
--   pass rate      = (Pass + Distinction) / all enrolments, OU's own definition
--   coursework_avg = weight-averaged TMA/CMA score of submitted work (plain average when weights are all 0)
--   engagement_pct = weeks with any VLE activity / weeks in the course (OULAD's attendance proxy)
--   at-risk        = engagement < 40%, or coursework average < 40 (OU pass mark), or 2+ missed assessments
--   attainment     = share of submitters scoring >= 40; level 3 at >= 70%, 2 at >= 60%, 1 at >= 50%, else 0
USE dw;

CREATE TABLE IF NOT EXISTS mart_student_term (
  id_student INT, code_module STRING, domain STRING, term STRING,
  gender STRING, age_band STRING, imd_band STRING, region STRING, highest_education STRING, disability STRING,
  studied_credits INT, num_prev_attempts INT, final_result STRING,
  coursework_avg DOUBLE, exam_score DOUBLE, assessments_due INT, assessments_submitted INT, missed INT,
  active_weeks INT, total_weeks INT, engagement_pct DOUBLE, total_clicks BIGINT,
  flag_low_engagement BOOLEAN, flag_low_score BOOLEAN, flag_missed BOOLEAN, is_at_risk BOOLEAN)
STORED AS ORC TBLPROPERTIES ('orc.bloom.filter.columns'='id_student');

WITH scores AS (
  SELECT s.id_student, s.code_module, s.term,
         coalesce(
           sum(CASE WHEN a.assessment_type <> 'Exam' THEN s.score * a.weight END)
             / nullif(sum(CASE WHEN a.assessment_type <> 'Exam' AND s.score IS NOT NULL THEN a.weight END), 0),
           avg(CASE WHEN a.assessment_type <> 'Exam' THEN s.score END)) AS coursework_avg,
         max(CASE WHEN a.assessment_type = 'Exam' THEN s.score END) AS exam_score
  FROM fact_assessment_score s
  JOIN dim_assessment a ON a.id_assessment = s.id_assessment
  GROUP BY s.id_student, s.code_module, s.term
),
-- Assessments a student should have submitted: all coursework, or only what was due before they withdrew.
due AS (
  SELECT e.id_student, e.code_module, e.term,
         count(a.id_assessment) AS due, count(s.id_assessment) AS submitted
  FROM fact_enrollment e
  JOIN dim_assessment a ON a.code_module = e.code_module AND a.term = e.term
  LEFT JOIN fact_assessment_score s ON s.id_student = e.id_student AND s.id_assessment = a.id_assessment
  WHERE a.assessment_type <> 'Exam'
    AND (e.date_unregistration IS NULL OR a.due_day <= e.date_unregistration)
  GROUP BY e.id_student, e.code_module, e.term
),
vle AS (
  SELECT d.id_student, d.code_module, d.term,
         count(DISTINCT floor(d.day / 7)) AS active_weeks, sum(d.clicks) AS clicks
  FROM fact_vle_daily d
  JOIN dim_offering o ON o.code_module = d.code_module AND o.term = d.term
  WHERE d.day >= 0 AND d.day < o.length_days
  GROUP BY d.id_student, d.code_module, d.term
),
base AS (
  SELECT e.id_student, e.code_module, c.domain, e.term,
         st.gender, st.age_band, st.imd_band, st.region, st.highest_education, st.disability,
         e.studied_credits, e.num_prev_attempts, e.final_result,
         round(sc.coursework_avg, 1) AS coursework_avg, round(sc.exam_score, 1) AS exam_score,
         CAST(coalesce(du.due, 0) AS INT) AS assessments_due,
         CAST(coalesce(du.submitted, 0) AS INT) AS assessments_submitted,
         CAST(coalesce(du.due, 0) - coalesce(du.submitted, 0) AS INT) AS missed,
         CAST(coalesce(v.active_weeks, 0) AS INT) AS active_weeks, o.total_weeks,
         round(100.0 * coalesce(v.active_weeks, 0) / o.total_weeks, 1) AS engagement_pct,
         CAST(coalesce(v.clicks, 0) AS BIGINT) AS total_clicks
  FROM fact_enrollment e
  JOIN dim_course c ON c.code_module = e.code_module
  JOIN dim_offering o ON o.code_module = e.code_module AND o.term = e.term
  JOIN dim_student st ON st.id_student = e.id_student
  LEFT JOIN scores sc ON sc.id_student = e.id_student AND sc.code_module = e.code_module AND sc.term = e.term
  LEFT JOIN due du ON du.id_student = e.id_student AND du.code_module = e.code_module AND du.term = e.term
  LEFT JOIN vle v ON v.id_student = e.id_student AND v.code_module = e.code_module AND v.term = e.term
)
INSERT OVERWRITE TABLE mart_student_term
SELECT id_student, code_module, domain, term, gender, age_band, imd_band, region, highest_education, disability,
       studied_credits, num_prev_attempts, final_result, coursework_avg, exam_score,
       assessments_due, assessments_submitted, missed, active_weeks, total_weeks, engagement_pct, total_clicks,
       engagement_pct < 40,
       coalesce(coursework_avg < 40, false),
       missed >= 2,
       engagement_pct < 40 OR coalesce(coursework_avg < 40, false) OR missed >= 2
FROM base;

-- Every enrolment twice: once under its term, once under 'ALL', so each mart gets an all-terms row.
-- explode() does it in one scan, where UNION ALL would double the Tez vertices.
CREATE OR REPLACE VIEW v_student_term_all AS
SELECT tk.term_key, id_student, code_module, domain, gender, age_band, imd_band, region,
       highest_education, disability, final_result, coursework_avg, engagement_pct, is_at_risk
FROM mart_student_term
LATERAL VIEW explode(array(term, 'ALL')) tk AS term_key;

CREATE TABLE IF NOT EXISTS mart_kpi_term (
  term STRING, students BIGINT, enrolments BIGINT, pass_rate DOUBLE, distinction_rate DOUBLE,
  fail_rate DOUBLE, withdrawal_rate DOUBLE, avg_coursework DOUBLE, avg_engagement DOUBLE,
  at_risk BIGINT, at_risk_bad_outcome_pct DOUBLE, engagement_score_corr DOUBLE) STORED AS ORC;
INSERT OVERWRITE TABLE mart_kpi_term
SELECT term_key, count(DISTINCT id_student), count(*),
       round(100.0 * sum(CASE WHEN final_result IN ('Pass', 'Distinction') THEN 1 ELSE 0 END) / count(*), 1),
       round(100.0 * sum(CASE WHEN final_result = 'Distinction' THEN 1 ELSE 0 END) / count(*), 1),
       round(100.0 * sum(CASE WHEN final_result = 'Fail' THEN 1 ELSE 0 END) / count(*), 1),
       round(100.0 * sum(CASE WHEN final_result = 'Withdrawn' THEN 1 ELSE 0 END) / count(*), 1),
       round(avg(coursework_avg), 1), round(avg(engagement_pct), 1),
       sum(CASE WHEN is_at_risk THEN 1 ELSE 0 END),
       round(100.0 * sum(CASE WHEN is_at_risk AND final_result IN ('Fail', 'Withdrawn') THEN 1 ELSE 0 END)
             / nullif(sum(CASE WHEN is_at_risk THEN 1 ELSE 0 END), 0), 1),
       round(corr(engagement_pct, coursework_avg), 3)
FROM v_student_term_all
GROUP BY term_key;

CREATE TABLE IF NOT EXISTS mart_course_term (
  code_module STRING, domain STRING, term STRING, enrolments BIGINT, passed BIGINT, distinction BIGINT,
  failed BIGINT, withdrawn BIGINT, pass_rate DOUBLE, withdrawal_rate DOUBLE, avg_coursework DOUBLE,
  avg_engagement DOUBLE, at_risk BIGINT) STORED AS ORC;
INSERT OVERWRITE TABLE mart_course_term
SELECT code_module, domain, term_key, count(*),
       sum(CASE WHEN final_result = 'Pass' THEN 1 ELSE 0 END),
       sum(CASE WHEN final_result = 'Distinction' THEN 1 ELSE 0 END),
       sum(CASE WHEN final_result = 'Fail' THEN 1 ELSE 0 END),
       sum(CASE WHEN final_result = 'Withdrawn' THEN 1 ELSE 0 END),
       round(100.0 * sum(CASE WHEN final_result IN ('Pass', 'Distinction') THEN 1 ELSE 0 END) / count(*), 1),
       round(100.0 * sum(CASE WHEN final_result = 'Withdrawn' THEN 1 ELSE 0 END) / count(*), 1),
       round(avg(coursework_avg), 1), round(avg(engagement_pct), 1),
       sum(CASE WHEN is_at_risk THEN 1 ELSE 0 END)
FROM v_student_term_all
GROUP BY code_module, domain, term_key;

CREATE TABLE IF NOT EXISTS mart_domain_term (
  domain STRING, term STRING, enrolments BIGINT, pass_rate DOUBLE, withdrawal_rate DOUBLE,
  avg_coursework DOUBLE, avg_engagement DOUBLE, at_risk BIGINT) STORED AS ORC;
INSERT OVERWRITE TABLE mart_domain_term
SELECT domain, term_key, count(*),
       round(100.0 * sum(CASE WHEN final_result IN ('Pass', 'Distinction') THEN 1 ELSE 0 END) / count(*), 1),
       round(100.0 * sum(CASE WHEN final_result = 'Withdrawn' THEN 1 ELSE 0 END) / count(*), 1),
       round(avg(coursework_avg), 1), round(avg(engagement_pct), 1),
       sum(CASE WHEN is_at_risk THEN 1 ELSE 0 END)
FROM v_student_term_all
GROUP BY domain, term_key;

-- Pass and withdrawal rates by demographic segment, e.g. deprivation (IMD) band or age band.
CREATE TABLE IF NOT EXISTS mart_segment (
  term STRING, dimension STRING, segment STRING, enrolments BIGINT, pass_rate DOUBLE,
  withdrawal_rate DOUBLE, avg_engagement DOUBLE) STORED AS ORC;
INSERT OVERWRITE TABLE mart_segment
SELECT term_key, dimension, segment, count(*),
       round(100.0 * sum(CASE WHEN final_result IN ('Pass', 'Distinction') THEN 1 ELSE 0 END) / count(*), 1),
       round(100.0 * sum(CASE WHEN final_result = 'Withdrawn' THEN 1 ELSE 0 END) / count(*), 1),
       round(avg(engagement_pct), 1)
FROM (
  -- Unpivot six demographic columns into (dimension, segment) rows in a single scan.
  SELECT term_key, d.dimension, d.segment, final_result, engagement_pct
  FROM v_student_term_all
  LATERAL VIEW explode(map(
    'imd_band', imd_band, 'age_band', age_band, 'highest_education', highest_education,
    'gender', gender, 'disability', disability, 'region', region)) d AS dimension, segment
) seg
GROUP BY term_key, dimension, segment;

-- Share of enrolled students active in the VLE each course week.
CREATE TABLE IF NOT EXISTS mart_engagement_weekly (
  code_module STRING, term STRING, week INT, active_students BIGINT, enrolled BIGINT, active_pct DOUBLE)
STORED AS ORC;
INSERT OVERWRITE TABLE mart_engagement_weekly
SELECT d.code_module, d.term, CAST(floor(d.day / 7) AS INT), count(DISTINCT d.id_student), en.enrolled,
       round(100.0 * count(DISTINCT d.id_student) / en.enrolled, 1)
FROM fact_vle_daily d
JOIN dim_offering o ON o.code_module = d.code_module AND o.term = d.term
JOIN (SELECT code_module, term, count(*) AS enrolled FROM fact_enrollment GROUP BY code_module, term) en
  ON en.code_module = d.code_module AND en.term = d.term
WHERE d.day >= 0 AND d.day < o.length_days
GROUP BY d.code_module, d.term, CAST(floor(d.day / 7) AS INT), en.enrolled;

-- Engagement in 10-point bands against results: the attendance-vs-grades view.
CREATE TABLE IF NOT EXISTS mart_engagement_bins (
  term STRING, band INT, band_label STRING, enrolments BIGINT, avg_coursework DOUBLE, pass_rate DOUBLE)
STORED AS ORC;
INSERT OVERWRITE TABLE mart_engagement_bins
SELECT term_key, band, concat(CAST(band * 10 AS STRING), '-', CAST(band * 10 + 10 AS STRING), '%'), count(*),
       round(avg(coursework_avg), 1),
       round(100.0 * sum(CASE WHEN final_result IN ('Pass', 'Distinction') THEN 1 ELSE 0 END) / count(*), 1)
FROM (
  SELECT term_key, least(CAST(floor(engagement_pct / 10) AS INT), 9) AS band, coursework_avg, final_result
  FROM v_student_term_all
) b
GROUP BY term_key, band;

CREATE TABLE IF NOT EXISTS mart_assessment_attainment (
  code_module STRING, term STRING, id_assessment INT, assessment_type STRING, due_day INT, weight DOUBLE,
  enrolled BIGINT, submitted BIGINT, avg_score DOUBLE, attainment_pct DOUBLE, level INT) STORED AS ORC;
INSERT OVERWRITE TABLE mart_assessment_attainment
SELECT code_module, term, id_assessment, assessment_type, due_day, weight, enrolled, submitted, avg_score,
       attainment_pct,
       CASE WHEN attainment_pct >= 70 THEN 3 WHEN attainment_pct >= 60 THEN 2
            WHEN attainment_pct >= 50 THEN 1 ELSE 0 END
FROM (
  SELECT a.code_module, a.term, a.id_assessment, a.assessment_type, a.due_day, a.weight, en.enrolled,
         count(s.score) AS submitted, round(avg(s.score), 1) AS avg_score,
         round(100.0 * sum(CASE WHEN s.score >= 40 THEN 1 ELSE 0 END) / nullif(count(s.score), 0), 1) AS attainment_pct
  FROM dim_assessment a
  JOIN (SELECT code_module, term, count(*) AS enrolled FROM fact_enrollment GROUP BY code_module, term) en
    ON en.code_module = a.code_module AND en.term = a.term
  LEFT JOIN fact_assessment_score s ON s.id_assessment = a.id_assessment
  GROUP BY a.code_module, a.term, a.id_assessment, a.assessment_type, a.due_day, a.weight, en.enrolled
) t;

-- Student drill-down: every assessment result, and VLE clicks per course week.
CREATE TABLE IF NOT EXISTS mart_student_assessment (
  id_student INT, code_module STRING, term STRING, id_assessment INT, assessment_type STRING,
  due_day INT, weight DOUBLE, date_submitted INT, score DOUBLE)
STORED AS ORC TBLPROPERTIES ('orc.bloom.filter.columns'='id_student');
INSERT OVERWRITE TABLE mart_student_assessment
SELECT s.id_student, a.code_module, a.term, a.id_assessment, a.assessment_type, a.due_day, a.weight,
       s.date_submitted, s.score
FROM fact_assessment_score s
JOIN dim_assessment a ON a.id_assessment = s.id_assessment;

CREATE TABLE IF NOT EXISTS mart_student_weekly (
  id_student INT, code_module STRING, term STRING, week INT, clicks BIGINT)
STORED AS ORC TBLPROPERTIES ('orc.bloom.filter.columns'='id_student');
INSERT OVERWRITE TABLE mart_student_weekly
SELECT d.id_student, d.code_module, d.term, CAST(floor(d.day / 7) AS INT), sum(d.clicks)
FROM fact_vle_daily d
JOIN dim_offering o ON o.code_module = d.code_module AND o.term = d.term
WHERE d.day >= 0 AND d.day < o.length_days
GROUP BY d.id_student, d.code_module, d.term, CAST(floor(d.day / 7) AS INT);

-- Staging: the OULAD CSVs exactly as downloaded. OpenCSVSerde strips quotes and reads every column as STRING;
-- typing and cleaning ('?' = missing) happen in 20_warehouse.hql.
CREATE DATABASE IF NOT EXISTS dw;
USE dw;

CREATE EXTERNAL TABLE IF NOT EXISTS stg_courses (
  code_module STRING, code_presentation STRING, module_presentation_length STRING)
ROW FORMAT SERDE 'org.apache.hadoop.hive.serde2.OpenCSVSerde'
STORED AS TEXTFILE LOCATION 'file:///data/landing/oulad/courses'
TBLPROPERTIES ('skip.header.line.count'='1');

CREATE EXTERNAL TABLE IF NOT EXISTS stg_assessments (
  code_module STRING, code_presentation STRING, id_assessment STRING,
  assessment_type STRING, due_date STRING, weight STRING)
ROW FORMAT SERDE 'org.apache.hadoop.hive.serde2.OpenCSVSerde'
STORED AS TEXTFILE LOCATION 'file:///data/landing/oulad/assessments'
TBLPROPERTIES ('skip.header.line.count'='1');

CREATE EXTERNAL TABLE IF NOT EXISTS stg_student_info (
  code_module STRING, code_presentation STRING, id_student STRING, gender STRING, region STRING,
  highest_education STRING, imd_band STRING, age_band STRING, num_of_prev_attempts STRING,
  studied_credits STRING, disability STRING, final_result STRING)
ROW FORMAT SERDE 'org.apache.hadoop.hive.serde2.OpenCSVSerde'
STORED AS TEXTFILE LOCATION 'file:///data/landing/oulad/studentInfo'
TBLPROPERTIES ('skip.header.line.count'='1');

CREATE EXTERNAL TABLE IF NOT EXISTS stg_student_registration (
  code_module STRING, code_presentation STRING, id_student STRING,
  date_registration STRING, date_unregistration STRING)
ROW FORMAT SERDE 'org.apache.hadoop.hive.serde2.OpenCSVSerde'
STORED AS TEXTFILE LOCATION 'file:///data/landing/oulad/studentRegistration'
TBLPROPERTIES ('skip.header.line.count'='1');

CREATE EXTERNAL TABLE IF NOT EXISTS stg_student_assessment (
  id_assessment STRING, id_student STRING, date_submitted STRING, is_banked STRING, score STRING)
ROW FORMAT SERDE 'org.apache.hadoop.hive.serde2.OpenCSVSerde'
STORED AS TEXTFILE LOCATION 'file:///data/landing/oulad/studentAssessment'
TBLPROPERTIES ('skip.header.line.count'='1');

CREATE EXTERNAL TABLE IF NOT EXISTS stg_student_vle (
  code_module STRING, code_presentation STRING, id_student STRING, id_site STRING,
  day STRING, sum_click STRING)
ROW FORMAT SERDE 'org.apache.hadoop.hive.serde2.OpenCSVSerde'
STORED AS TEXTFILE LOCATION 'file:///data/landing/oulad/studentVle'
TBLPROPERTIES ('skip.header.line.count'='1');

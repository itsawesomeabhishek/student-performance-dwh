# Shown on the "Data and Hive" page. "##" starts a group, "###" a question, and the text below it is the answer.

## The project

### What does this project do?
It builds a **data warehouse** for student results. Apache Hive takes six raw files, cleans and joins them, and saves small result tables. This Python app shows those tables, so a teacher can see who passes, who leaves and who may need help.

### What is a data warehouse?
One organised place for data that comes from many files or systems. It is built for **questions and reports**, not for daily work such as entering marks.

### How is a warehouse different from a normal database?
A normal database (OLTP) handles many small changes, such as saving one mark. A warehouse (OLAP) reads a lot of history at once to answer questions, such as the pass rate of every course.

### Which tools did you use?
**Apache Hive** for the warehouse, **HiveQL** for the code, **Docker** to run Hive, **PostgreSQL** for Hive's own notes about its tables, and **Python** for this app: pandas reads the results, **Matplotlib and Seaborn** draw the Python charts, and Streamlit makes the pages.

### Is this machine learning?
No. It uses counting, averages and clear rules. Nothing is trained. A prediction model could be a next step.

## The data

### Where does the data come from?
From the **Open University Learning Analytics Dataset (OULAD)** by Kuzilek, Hlosta and Zdrahal, published in 2017. It has 32,593 enrolments by 28,785 real students in 7 courses, from 2013 and 2014.

### Why are there more enrolments than students?
An enrolment is one student in one course in one term. Some students took more than one course or tried again, so they are counted more than once.

### Is it safe to show student data?
The authors removed the names and changed the student numbers before publishing. The licence (CC BY 4.0) allows reuse when the source is named.

### What was wrong in the raw data, and what did you do?
Missing values are written as `?`. The warehouse turns them into empty values, so they never count as zero. An unknown area is kept as its own group called "Unknown". Exam marks were not published for most courses, so the app says so instead of showing zero.

### There is no attendance in the data. What did you use?
**Weekly activity.** These are online courses, so a student counts as active in a week when they opened the course at least once. It is a stand-in for attendance and not the same thing.

## The warehouse

### What is a star schema?
A design with **fact tables** in the middle and **dimension tables** around them. Here the facts are enrolments, scores and daily clicks. The dimensions are student, course, term, offering and assessment.

### What is the difference between a fact and a dimension?
A fact is something that happened and can be counted, such as a score. A dimension describes it: who, what and when.

### What does ETL mean?
**Extract, Transform, Load.** This project loads the raw files first and transforms them inside Hive, so the exact name is **ELT**.

### Why did you use staging tables?
They keep an untouched copy of the raw files as tables. If a number looks wrong later, it can be compared with the original.

### What is a data mart?
A small table made for one kind of question. For example, `mart_course_term` has one row for each course and term, so the app does not have to read millions of rows.

### What is an external table in Hive?
Hive only points at files that already exist. Dropping the table removes the description, but the files stay. The staging tables are external.

### Why did you use the ORC format?
ORC stores data column by column and compresses it. A query that needs two columns reads only those two, so it is much faster than CSV.

### What is partitioning, and where did you use it?
Splitting a table into folders by a column. The fact tables are partitioned by **term**, so a query about one term can skip the others.

### What is the Hive metastore?
The place where Hive keeps the names, columns and file locations of its tables. Here it is stored in PostgreSQL. The data itself is in files.

### What happens if you run the pipeline twice?
You get the same tables. Every load uses `INSERT OVERWRITE`, which replaces the old rows instead of adding them again. This is called **idempotent**.

### Why Hive and not MySQL?
The biggest file has 10.6 million rows. One computer with MySQL could also handle that. Hive was chosen to learn the big data way: the same HiveQL can run on many computers when the data grows.

## The results

### How do you calculate the pass rate?
(Pass + Distinction) divided by **all** enrolments, including students who left. For all terms it is 47.2%.

### What is your most important finding?
Results go together with activity. Among enrolments active in under 10% of the weeks, 0.2% passed. Among those active in 90% or more, 95.6% passed.

### Does being active cause students to pass?
This data **cannot prove it**. A student who left early cannot be active later, so part of the gap appears by itself. Motivation, time or health could also affect both.

### How do you decide that a student is at risk?
When at least one is true: active in under 40% of weeks, a coursework mark under 40, or 2 or more missed assessments. The rule flags 17,142 enrolments, and 87.8% of those failed or left.

### Can the at-risk rule warn a teacher early?
Not as it is. It uses the whole course, so it looks back. An early warning would need the same rule on only the first weeks, and a new test of how often it is right.

### What are precision and recall?
**Precision:** of the flagged enrolments, how many really failed or left (87.8%). **Recall:** of everyone who failed or left, how many the rule flagged (87.4%).

### Is it fair to compare areas, ages or disability?
It is useful for seeing which groups may need more support. It must not be used to judge one person, because it shows a group average and not a reason.

## Quality and limits

### How do you know the numbers are right?
Nine checks run after every load. They compare row counts and totals with the raw files, and look for missing links and impossible scores. If one fails, the whole run is marked as failed.

### Is the app connected to Hive live?
No. The app reads saved results from the last run. Hive needs several gigabytes of memory, which a free website does not give. `scripts/export_marts.py` copies new results from Hive into the app.

### What are the limits of this project?
The data is from one university, only online courses, and from 2013 and 2014. The results may not be true for another college. The pipeline runs on one computer and has not been tested on a cluster.

### What would you improve next?
An early warning that uses only the first weeks, automatic runs on a schedule, and newer data from another university.

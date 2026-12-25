# Student Performance Data Warehouse

**Live dashboard:** https://abhishek-student-performance-dwh.streamlit.app

**Who passes, and why do others leave?** This project loads real, anonymous records of 28,785 Open University students into an **Apache Hive** data warehouse and explains the results in a **Streamlit** app.

## What you can do in the app

| Section | What it answers |
| --- | --- |
| Landing page | What do the results look like, and what is the big clue? |
| Overview | How did every term and course end? |
| Performance | Do results differ by course, term or background? |
| Engagement | How active was each class, week by week? |
| At risk | Who does the rule flag, and what happens when you change the limits? |
| Outcomes | How did each assessment go? |
| Lookup | What is the story of one student or one course? |
| Data and Hive | Dataset, star schema, real HiveQL, data checks and likely viva questions |

Every question has two charts from the same numbers: our own drawing (`drawn.py`) and a Python chart made with Matplotlib and Seaborn (`charts.py`). Below them are a short summary, the code and the numbers. **Take the tour** and Bizzy the bee walks you through the project in 10 stops.

## How it works

```
6 CSV files  ->  staging  ->  star schema  ->  data marts  ->  9 checks  ->  data/marts  ->  app
   OULAD         as text      5 dimensions,    small answer    totals must     saved for     Python
                              3 facts (ORC)    tables          match           the app
```

- `warehouse/hql/` has the HiveQL, one file for each step.
- `app/` has the Streamlit app: `dashboard.py` starts it, `landing.py` is the first page, `sections.py` the seven sections, `charts.py` and `drawn.py` the charts, `tour.py` the tour and `questions.md` the viva questions.
- `data/marts/` has the saved results. The app reads only these, so it does not need Hive to run.

## Run the app

Needs Python 3.11 or newer.

```bash
pip install -r requirements.txt
streamlit run app/dashboard.py
```

Run the tests with `python -m unittest discover tests`.

## Rebuild the numbers with Hive

Needs Docker, and Git Bash on Windows. Hive alone may use up to 3 GB of memory. The dataset is 443 MB.

```bash
cp .env.example .env                 # then set your own password in .env
docker compose up -d --build         # start Hive
bash warehouse/fetch_oulad.sh        # download the dataset
bash warehouse/run_etl.sh            # load it and run the checks, 4 to 6 minutes
python scripts/export_marts.py       # copy the results into data/marts
docker compose stop
```

## The rules

- **Pass rate:** (Pass + Distinction) / all enrolments, including students who left.
- **Engagement:** the share of course weeks in which the student opened the online course. It stands in for attendance, which the dataset does not have.
- **At risk:** active in under 40% of weeks, or a coursework mark under 40, or 2 or more missed assessments. It uses the whole course, so it explains the past and is not an early warning.

## Limits

One university, online courses only, 2013 and 2014. The results show patterns and do not prove causes. Hive runs on one computer here and has not been tested on a cluster.

## Credits

- Data: [Open University Learning Analytics Dataset](https://analyse.kmi.open.ac.uk/open_dataset) by Kuzilek, Hlosta and Zdrahal (2017), CC BY 4.0. The project sums and joins the original files.
- People: [Open Peeps](https://www.openpeeps.com/) by Pablo Stanley, CC0, coloured for this project. Bizzy the bee is original.

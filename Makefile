# University-Wide Student Academic Performance Data Warehouse
#   make up && make load   -> start HiveServer2, generate data, build warehouse, run DQ + queries
#   make test              -> automated checks + short summary
#   make dashboard         -> Streamlit dashboard on http://localhost:8501
#   make down              -> stop HiveServer2
#
# Hive runs natively (no Docker): scripts/hive_local.py starts HiveServer2 from HIVE_HOME
# with the project-local config in hive_local/conf (embedded Derby, local FS, local MR).

ifeq ($(OS),Windows_NT)
  PY           := .venv/Scripts/python.exe
  BOOTSTRAP_PY ?= py -3.11
else
  PY           := .venv/bin/python
  BOOTSTRAP_PY ?= python3.11
endif

BEELINE := $(PY) scripts/hive_local.py beeline -f

.PHONY: help venv up data warehouse dq queries load test dashboard down clean

help:
	@echo "make up | load | test | dashboard | down | clean"

venv: $(PY)

$(PY):
	$(BOOTSTRAP_PY) -m venv .venv
	$(PY) -m pip install --upgrade pip
	$(PY) -m pip install -r requirements.txt

up: venv
	$(PY) scripts/hive_local.py start

data: venv
	$(PY) scripts/enrich_data.py

warehouse:
	$(BEELINE) hive/01_staging.hql
	$(BEELINE) hive/02_warehouse.hql
	$(BEELINE) hive/03_marts.hql

dq:
	$(BEELINE) hive/04_dq_checks.hql

queries: venv
	$(PY) scripts/run_queries.py

load: data warehouse dq queries

test: venv
	$(PY) tests/run_tests.py

dashboard: venv
	$(PY) -m streamlit run app/dashboard.py

down:
	$(PY) scripts/hive_local.py stop

clean: down
	$(PY) -c "import shutil; [shutil.rmtree(p, ignore_errors=True) for p in ('hive_local/metastore_db', 'hive_local/warehouse', 'hive_local/scratch', 'hive_local/scratch_local', 'hive_local/logs')]"

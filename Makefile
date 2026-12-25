PY ?= $(if $(wildcard .venv/bin/python),.venv/bin/python,python3)
A := data/analysis
# Run notebooks with the repo's .venv, not a python3 kernel from the user's own Jupyter setup.
export JUPYTER_PREFER_ENV_PATH := 1

# Data-engineering deliverable: the analysis-ready table data/analysis/data_jobs.parquet.
all: $(A)/data_jobs.parquet

setup:
	@$(PY) -c 'import sys; sys.exit(sys.version_info < (3, 12) and "Python 3.12 or newer is required; found " + sys.version.split()[0] + " at " + sys.executable)'
	test -x .venv/bin/python || python3 -m venv .venv
	.venv/bin/python -m pip install -r analysis/requirements.txt -r dashboard/requirements.txt

data: export

data/raw/VietJobs.csv: analysis/01_fetch.py
	$(PY) analysis/01_fetch.py

$(A)/jobs.parquet: analysis/02_prepare.py analysis/locations.csv data/raw/VietJobs.csv data/CareerMapVN_jobs.csv
	$(PY) analysis/02_prepare.py

$(A)/candidates.parquet: analysis/03_candidates.py analysis/skills.tsv $(A)/jobs.parquet
	$(PY) analysis/03_candidates.py

# Calls the LLM API only for rows missing from the committed cache llm_labels.jsonl.
$(A)/labels.parquet: analysis/04_llm_label.py $(A)/candidates.parquet
	$(PY) analysis/04_llm_label.py

$(A)/data_jobs.parquet: analysis/06_skills.py analysis/skills.tsv $(A)/labels.parquet
	$(PY) analysis/06_skills.py

export: $(A)/data_jobs.parquet
	$(PY) analysis/export.py

analysis: export
	$(PY) analysis/07_analyze.py
	$(PY) analysis/08_salary.py
	mkdir -p outputs/01_job_distribution
	$(PY) -m nbconvert --execute --to notebook --ExecutePreprocessor.kernel_name=python3 --output-dir=$(A)/results scripts/[0-9]*.ipynb

# Human validation: `make validation-sheets`, fill both CSVs, then `make validation-report`.
validation-sheets: $(A)/labels.parquet
	$(PY) analysis/05_validate.py sample

validation-report: $(A)/labels.parquet
	$(PY) analysis/05_validate.py score

# Deliberately re-pin the crawl snapshot to the current crawler CSV (new rows then need LLM labels).
snapshot:
	$(PY) analysis/02_prepare.py --refresh-snapshot

test:
	$(PY) analysis/test_analysis.py
	$(PY) dashboard/test_app.py

# Final report: rerun every analysis, then render report/report.md -> report/report.pdf.
report: analysis
	$(PY) report/build_report.py

# Interactive dashboard (reads dashboard/data_jobs.csv.gz written by `make export`).
dashboard:
	$(PY) -m streamlit run dashboard/app.py

docker:
	docker build -t careermapvn . && docker run --rm -v "$$(pwd)/$(A)/export:/app/$(A)/export" careermapvn

.PHONY: setup data all export analysis report dashboard test validation-sheets validation-report snapshot docker

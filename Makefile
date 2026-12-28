PYTHON ?= uv run python
RAW_FILE ?= data/raw/trades.csv
CLEAN_FILE ?= data/clean/trades.parquet
DB_PATH ?= data/warehouse.duckdb

.PHONY: demo ingest warehouse metrics pipeline dashboard measures reconcile test

demo:
	$(MAKE) pipeline RAW_FILE=examples/trades.csv

ingest:
	$(PYTHON) -m pipeline.ingest --input "$(RAW_FILE)" --output "$(CLEAN_FILE)"

warehouse: ingest
	$(PYTHON) -m pipeline.load_warehouse --input "$(CLEAN_FILE)" --database "$(DB_PATH)"

metrics: warehouse
	$(PYTHON) -m metrics.calculate --database "$(DB_PATH)"

pipeline: metrics

dashboard: warehouse
	TRADE_DB_PATH="$(DB_PATH)" uv run streamlit run dashboard/app.py

measures:
	$(PYTHON) -m pipeline.build_measure_results --database "$(DB_PATH)"

reconcile:
	$(PYTHON) -m pipeline.reconcile_statuses

test:
	uv run python -m pytest

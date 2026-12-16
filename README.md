# Trade Profit Analysis

## Setup and run

Install [uv](https://docs.astral.sh/uv/), then run:

```bash
uv sync
uv run python --version
make demo
make test
```

`uv sync` creates a virtual environment using Python 3.11 or later and installs the project dependencies. If a compatible Python version is not installed, uv can install one automatically.

## Pipeline

The demo loads `examples/trades.csv`, validates the trades with Pandera and Great Expectations, writes a clean Parquet file, loads a DuckDB warehouse, and prints the shared metrics. For your own data, place a CSV or Parquet file at `data/raw/trades.csv` and run `make pipeline`.

Input data must contain `trade_id`, `quantity`, `price`, and `profit`. `symbol` and `trade_date` are optional; missing symbols become `UNKNOWN`, and missing trade dates remain null. Trade IDs must be unique, quantities and prices must be greater than zero, and profits may be positive, negative, or zero. Configure the input, clean-data, and warehouse locations with `RAW_FILE`, `CLEAN_FILE`, and `DB_PATH`, for example `make pipeline RAW_FILE=data/raw/my_trades.csv`.

## Repository layout

- `pipeline/`: ingestion, validation, warehouse loading, and pipeline orchestration
- `sql/`: DuckDB warehouse tables
- `metrics/`: each warehouse metric is defined once
- `notebooks/`: exploratory analysis only
- `dashboard/`: Streamlit dashboard
- `tests/`: automated tests and fixtures
- `data/raw/`, `data/clean/`: local data, excluded from Git
- `Makefile`: common pipeline and development commands
- `.github/workflows/ci.yml`: CI on Python 3.11, 3.12, and 3.13

Run the dashboard after loading data with `make dashboard`.

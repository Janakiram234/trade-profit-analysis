# Trade Profit Analysis

## Setup

Install [uv](https://docs.astral.sh/uv/), then run:

```bash
uv sync
uv run python --version
uv run python -c "import pandas; print(pandas.__version__)"
uv run python -c "import duckdb; print(duckdb.__version__)"
uv run python -c "import pandera; print(pandera.__version__)"
uv run python -c "import great_expectations as gx; print(gx.__version__)"
uv run python examples/validate_trades.py
```

`uv sync` creates a `.venv` using Python 3.11 or later and installs the project dependencies. If a compatible Python version is not installed, uv can install its managed Python version automatically.

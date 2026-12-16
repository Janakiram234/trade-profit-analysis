import argparse
from pathlib import Path

from metrics.calculate import calculate_metrics
from pipeline.ingest import ingest_file
from pipeline.load_warehouse import load_warehouse


def run_pipeline(
    input_path: Path, clean_path: Path, database_path: Path
) -> dict[str, int | float]:
    ingest_file(input_path, clean_path)
    load_warehouse(clean_path, database_path)
    return calculate_metrics(database_path)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the full trade analysis pipeline.")
    parser.add_argument("--input", type=Path, default=Path("data/raw/trades.csv"))
    parser.add_argument("--clean", type=Path, default=Path("data/clean/trades.parquet"))
    parser.add_argument("--database", type=Path, default=Path("data/warehouse.duckdb"))
    args = parser.parse_args()
    for name, value in run_pipeline(args.input, args.clean, args.database).items():
        print(f"{name}: {value}")


if __name__ == "__main__":
    main()

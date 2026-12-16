import argparse
from pathlib import Path

import duckdb

from metrics.definitions import METRICS


def calculate_metrics(database_path: Path) -> dict[str, int | float]:
    if not database_path.is_file():
        raise FileNotFoundError(f"DuckDB warehouse not found: {database_path}")
    results = {}
    with duckdb.connect(str(database_path), read_only=True) as connection:
        for name, query in METRICS.items():
            results[name] = connection.execute(query).fetchone()[0]
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="Calculate canonical trade metrics.")
    parser.add_argument("--database", type=Path, default=Path("data/warehouse.duckdb"))
    args = parser.parse_args()
    for name, value in calculate_metrics(args.database).items():
        print(f"{name}: {value}")


if __name__ == "__main__":
    main()

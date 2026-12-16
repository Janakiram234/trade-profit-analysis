import argparse
from pathlib import Path

import duckdb
import pandas as pd


WAREHOUSE_SQL = Path(__file__).resolve().parents[1] / "sql" / "warehouse.sql"


def load_warehouse(input_path: Path, database_path: Path) -> int:
    if not input_path.is_file():
        raise FileNotFoundError(f"Clean trade file not found: {input_path}")
    trades = pd.read_parquet(input_path)
    database_path.parent.mkdir(parents=True, exist_ok=True)

    with duckdb.connect(str(database_path)) as connection:
        connection.execute(WAREHOUSE_SQL.read_text(encoding="utf-8"))
        connection.register("incoming_trades", trades)
        connection.execute("BEGIN TRANSACTION")
        try:
            connection.execute("DELETE FROM fact_trades")
            connection.execute("DELETE FROM dim_symbols")
            connection.execute(
                "INSERT INTO dim_symbols SELECT DISTINCT symbol FROM incoming_trades"
            )
            connection.execute(
                """
                INSERT INTO fact_trades
                    (trade_id, symbol, trade_date, quantity, price, profit)
                SELECT
                    trade_id, symbol, trade_date, quantity, price, profit
                FROM incoming_trades
                """
            )
            connection.execute("COMMIT")
        except Exception:
            connection.execute("ROLLBACK")
            raise
        finally:
            connection.unregister("incoming_trades")
    return len(trades)


def main() -> None:
    parser = argparse.ArgumentParser(description="Load clean trades into DuckDB.")
    parser.add_argument("--input", type=Path, default=Path("data/clean/trades.parquet"))
    parser.add_argument("--database", type=Path, default=Path("data/warehouse.duckdb"))
    args = parser.parse_args()
    count = load_warehouse(args.input, args.database)
    print(f"Loaded {count} trades into {args.database}")


if __name__ == "__main__":
    main()

import argparse
from pathlib import Path

import duckdb
import pandas as pd

from metrics.definitions import ANALYTICAL_QUERIES, MEASURE_SQL_FILES

MEASURE_TABLES = {
    "daily_purchase_vs_kolar": ("R12", "result_purchase_price_vs_market"),
    "daily_sale_vs_kolar": ("R12", "result_sale_price_vs_market"),
    "sale_price_by_buyer_grade": ("R13", "result_sale_price_by_buyer_grade"),
    "payment_delays": ("R14", "result_payment_delays"),
    "sourcing_volume_by_month": ("R15", "result_sourcing_volume_by_month"),
    "rejection_by_collection_month_grade": (
        "R16",
        "result_rejection_by_collection_month_grade",
    ),
    "buyer_margin_by_month_grade": ("R17", "result_buyer_margin_by_month_grade"),
    "glut_day_purchase_vs_kolar": ("R18", "result_glut_day_analysis"),
}

TRANSACTION_INPUTS = {
    "R12": {
        "txn_date",
        "txn_type",
        "grade",
        "destination_market",
        "qty_kg",
        "gross_amount",
    },
    "R13": {"txn_type", "party_code", "grade", "qty_kg", "gross_amount"},
    "R14": {"txn_type", "party_code", "days_to_pay"},
    "R15": {"txn_type", "txn_date", "collection_point", "qty_kg"},
    "R16": {
        "txn_type",
        "txn_date",
        "collection_point",
        "grade",
        "qty_kg",
        "rejected_qty_kg",
    },
    "R17": {
        "txn_type",
        "txn_date",
        "party_code",
        "grade",
        "qty_kg",
        "gross_amount",
        "good_qty_kg",
        "rejected_qty_kg",
        "destination_market",
        "freight_cost",
    },
    "R18": {"txn_date", "txn_type", "grade", "qty_kg", "gross_amount"},
}
MARKET_INPUTS = {
    "R12": {
        "price_date",
        "market_name",
        "min_price_kg",
        "modal_price_kg",
        "max_price_kg",
    },
    "R18": {
        "price_date",
        "market_name",
        "min_price_kg",
        "modal_price_kg",
        "max_price_kg",
        "arrivals_tonnes",
    },
}


def validate_measure_inputs(
    transactions: pd.DataFrame, market_prices: pd.DataFrame
) -> None:
    transaction_columns = set(transactions.columns)
    market_columns = set(market_prices.columns)
    for requirement, required_columns in TRANSACTION_INPUTS.items():
        missing = sorted(required_columns - transaction_columns)
        if missing:
            raise ValueError(
                f"Clean transaction table is missing columns required for "
                f"{requirement}: {', '.join(missing)}"
            )
    for requirement, required_columns in MARKET_INPUTS.items():
        missing = sorted(required_columns - market_columns)
        if missing:
            raise ValueError(
                f"Clean market-price table is missing columns required for "
                f"{requirement}: {', '.join(missing)}"
            )


def build_measure_result_tables(connection: duckdb.DuckDBPyConnection) -> list[dict]:
    audit_rows = []
    for key, (requirement, table_name) in MEASURE_TABLES.items():
        query = ANALYTICAL_QUERIES[key]
        connection.execute(
            f'CREATE OR REPLACE TABLE "{table_name}" AS {query}'
        )
        row_count = connection.execute(
            f'SELECT COUNT(*) FROM "{table_name}"'
        ).fetchone()[0]
        if row_count == 0:
            raise ValueError(
                f"{requirement} result table {table_name} is empty. "
                "Check the clean transaction and market-price coverage."
            )

        empty_columns = []
        for column_name, column_type, *_ in connection.execute(
            f'DESCRIBE SELECT * FROM "{table_name}"'
        ).fetchall():
            column = '"' + column_name.replace('"', '""') + '"'
            empty_check = f"{column} IS NULL"
            if column_type.upper().startswith(("VARCHAR", "CHAR", "TEXT")):
                empty_check += f" OR trim({column}) = ''"
            empty_count = connection.execute(
                f'SELECT COUNT(*) FROM "{table_name}" WHERE {empty_check}'
            ).fetchone()[0]
            if empty_count:
                empty_columns.append(column_name)

        if empty_columns:
            raise ValueError(
                f"{requirement} result table {table_name} has empty measure "
                f"columns: {', '.join(empty_columns)}"
            )
        audit_rows.append(
            {
                "requirement": requirement,
                "table_name": table_name,
                "sql_file": MEASURE_SQL_FILES[key],
                "row_count": row_count,
                "empty_columns": "none",
            }
        )

    connection.execute(
        """
        CREATE OR REPLACE TABLE measure_result_audit (
            requirement VARCHAR NOT NULL,
            table_name VARCHAR NOT NULL,
            sql_file VARCHAR NOT NULL,
            row_count BIGINT NOT NULL,
            empty_columns VARCHAR NOT NULL
        )
        """
    )
    connection.executemany(
        "INSERT INTO measure_result_audit VALUES (?, ?, ?, ?, ?)",
        [
            (
                row["requirement"],
                row["table_name"],
                row["sql_file"],
                row["row_count"],
                row["empty_columns"],
            )
            for row in audit_rows
        ],
    )
    return audit_rows


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Build and validate BRD measure result tables in DuckDB."
    )
    parser.add_argument("--clean-dir", type=Path, default=Path("data/clean"))
    parser.add_argument("--database", type=Path, default=Path("data/warehouse.duckdb"))
    args = parser.parse_args()

    transaction_path = args.clean_dir / "transactions_clean.parquet"
    market_path = args.clean_dir / "agmarknet_clean.parquet"
    for path in (transaction_path, market_path):
        if not path.is_file():
            raise FileNotFoundError(f"Missing clean input table: {path}")
    validate_measure_inputs(
        pd.read_parquet(transaction_path),
        pd.read_parquet(market_path),
    )

    with duckdb.connect(str(args.database)) as connection:
        results = build_measure_result_tables(connection)
    for result in results:
        print(
            f"{result['requirement']} | {result['table_name']} | "
            f"rows={result['row_count']} | empty_columns={result['empty_columns']}"
        )


if __name__ == "__main__":
    main()

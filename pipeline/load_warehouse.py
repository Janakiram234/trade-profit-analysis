import argparse
from pathlib import Path

import duckdb
import pandas as pd

from pipeline.farmer_privacy import (
    assert_no_personal_columns,
    assert_valid_farmer_codes,
)

WAREHOUSE_SQL = Path(__file__).resolve().parents[1] / "sql" / "warehouse.sql"


def load_warehouse(clean_dir: Path, database_path: Path) -> dict[str, int]:
    txns_path = clean_dir / "transactions_clean.parquet"
    mkt_path = clean_dir / "agmarknet_clean.parquet"
    recon_path = clean_dir / "reconciliation_log.parquet"

    for p in (txns_path, mkt_path, recon_path):
        if not p.is_file():
            raise FileNotFoundError(f"Missing clean artifact: {p}")

    txns = pd.read_parquet(txns_path)
    mkt = pd.read_parquet(mkt_path)
    recon = pd.read_parquet(recon_path)

    # Enforce privacy before loading warehouse tables.
    # BRD R9, R11 and Annexure A.4.
    assert_no_personal_columns(txns)
    assert_valid_farmer_codes(txns)
    assert_no_personal_columns(mkt)
    assert_no_personal_columns(recon)

    database_path.parent.mkdir(parents=True, exist_ok=True)

    with duckdb.connect(str(database_path)) as con:
        con.execute(WAREHOUSE_SQL.read_text(encoding="utf-8"))
        con.register("df_txns", txns)
        con.register("df_mkt", mkt)
        con.register("df_recon", recon)

        con.execute("BEGIN TRANSACTION")
        try:
            for tbl in (
                "fact_transactions",
                "fact_market_prices",
                "dim_farmers",
                "dim_buyers",
                "dim_collection_points",
                "dim_markets",
                "dim_calendar",
                "audit_reconciliation",
            ):
                con.execute(f"DELETE FROM {tbl}")

            # Load unique farmer codes only (BRD R9).
            con.execute(
                """
                INSERT INTO dim_farmers (party_code)
                SELECT DISTINCT party_code
                FROM df_txns
                WHERE txn_type = 'PURCHASE'
                """
            )
            con.execute(
                """
                INSERT INTO dim_buyers (party_code, buyer_channel, default_market)
                SELECT
                    party_code,
                    CASE
                        WHEN FIRST(destination_market) = 'Direct-MT' THEN 'Modern Trade'
                        WHEN FIRST(destination_market) = 'Hosur' THEN 'Processing'
                        WHEN FIRST(destination_market) IN ('Azadpur', 'Delhi', 'Hyderabad', 'Chennai') THEN 'Outstation Agent'
                        ELSE 'APMC Trader'
                    END AS buyer_channel,
                    FIRST(destination_market)
                FROM df_txns
                WHERE txn_type = 'SALE'
                GROUP BY party_code
                """
            )
            con.execute(
                """
                INSERT INTO dim_collection_points (collection_point)
                SELECT DISTINCT collection_point FROM df_txns WHERE collection_point IS NOT NULL
                """
            )
            con.execute(
                """
                INSERT INTO dim_markets (market_name, agmarknet_name, freight_rate_per_kg)
                VALUES
                    ('Kolar APMC', 'Kolar APMC', 0.15),
                    ('Chintamani APMC', 'Chintamani APMC', 0.15),
                    ('Hosur', NULL, 0.15),
                    ('Direct-MT', 'Kolar APMC', 0.15),
                    ('Azadpur', NULL, 1.20),
                    ('Hyderabad', NULL, 0.70),
                    ('Chennai', NULL, 0.70)
                """
            )
            con.execute(
                """
                INSERT INTO fact_market_prices
                SELECT price_date, market_name, variety, min_price_kg, max_price_kg, modal_price_kg, arrivals_tonnes, source_file
                FROM df_mkt
                """
            )
            con.execute(
                """
                WITH cal AS (
                    SELECT UNNEST(generate_series(DATE '2025-12-01', DATE '2026-11-30', INTERVAL 1 DAY))::DATE AS cal_date
                ),
                kolar_arrivals AS (
                    SELECT price_date, SUM(arrivals_tonnes) AS total_arrivals
                    FROM fact_market_prices
                    WHERE market_name = 'Kolar APMC'
                    GROUP BY price_date
                ),
                p90 AS (
                    SELECT quantile_cont(total_arrivals, 0.90) AS cutoff FROM kolar_arrivals
                )
                INSERT INTO dim_calendar
                SELECT
                    c.cal_date,
                    EXTRACT(YEAR FROM c.cal_date)::INTEGER,
                    EXTRACT(MONTH FROM c.cal_date)::INTEGER,
                    strftime(c.cal_date, '%b %Y'),
                    EXTRACT(WEEK FROM c.cal_date)::INTEGER,
                    strftime(c.cal_date, '%A'),
                    COALESCE(ka.total_arrivals >= (SELECT cutoff FROM p90), FALSE)
                FROM cal c
                LEFT JOIN kolar_arrivals ka ON c.cal_date = ka.price_date
                """
            )
            con.execute(
                """
                INSERT INTO fact_transactions
                SELECT
                    txn_no, source_file, txn_date, txn_type, party_code,
                    collection_point, destination_market, variety, grade,
                    qty_kg, rate_per_kg, gross_amount, reject_pct,
                    good_qty_kg, rejected_qty_kg, freight_rate_kg, freight_cost,
                    pay_date, CAST(days_to_pay AS INTEGER), truck_no,
                    row_status, correction_reasons
                FROM df_txns
                """
            )
            con.execute("INSERT INTO audit_reconciliation SELECT * FROM df_recon")
            con.execute("COMMIT")
        except Exception:
            con.execute("ROLLBACK")
            raise

    return {"transactions": len(txns), "market_prices": len(mkt)}


def main() -> None:
    parser = argparse.ArgumentParser(description="Load clean Parquet tables into DuckDB.")
    parser.add_argument("--clean-dir", type=Path, default=Path("data/clean"))
    parser.add_argument("--database", type=Path, default=Path("data/warehouse.duckdb"))
    args = parser.parse_args()
    counts = load_warehouse(args.clean_dir, args.database)
    print(f"Loaded warehouse: {counts}")


if __name__ == "__main__":
    main()


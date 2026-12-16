import tempfile
import unittest
from pathlib import Path

import duckdb
import pandas as pd
from pandera.errors import SchemaError

from metrics.calculate import calculate_metrics
from pipeline.ingest import normalize_trades
from pipeline.load_warehouse import load_warehouse


class IngestionTests(unittest.TestCase):
    def test_normalizes_optional_columns(self):
        trades = pd.DataFrame(
            {"trade_id": ["T-1"], "quantity": [2], "price": [10], "profit": [3]}
        )
        result = normalize_trades(trades)
        self.assertEqual(result.loc[0, "symbol"], "UNKNOWN")
        self.assertIsNone(result.loc[0, "trade_date"])

    def test_rejects_duplicate_trade_ids(self):
        trades = pd.DataFrame(
            {
                "trade_id": ["T-1", "T-1"],
                "quantity": [2, 1],
                "price": [10, 5],
                "profit": [3, 1],
            }
        )
        with self.assertRaises(SchemaError):
            normalize_trades(trades)

    def test_rejects_non_positive_quantity(self):
        trades = pd.DataFrame(
            {"trade_id": ["T-1"], "quantity": [0], "price": [10], "profit": [3]}
        )
        with self.assertRaises(SchemaError):
            normalize_trades(trades)

    def test_rejects_missing_trade_id(self):
        trades = pd.DataFrame(
            {"trade_id": [None], "quantity": [2], "price": [10], "profit": [3]}
        )
        with self.assertRaisesRegex(ValueError, "trade_id"):
            normalize_trades(trades)


class WarehouseTests(unittest.TestCase):
    def test_loads_trades_and_calculates_metrics(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            input_path = root / "trades.parquet"
            database_path = root / "warehouse.duckdb"
            pd.DataFrame(
                {
                    "trade_id": ["T-1", "T-2", "T-3"],
                    "symbol": ["ABC", "ABC", "XYZ"],
                    "trade_date": [
                        pd.Timestamp("2026-01-01").date(),
                        pd.Timestamp("2026-01-02").date(),
                        None,
                    ],
                    "quantity": [2.0, 1.0, 4.0],
                    "price": [10.0, 5.0, 3.0],
                    "profit": [12.0, -3.0, 0.0],
                }
            ).to_parquet(input_path, index=False)

            self.assertEqual(load_warehouse(input_path, database_path), 3)
            self.assertEqual(load_warehouse(input_path, database_path), 3)
            metrics = calculate_metrics(database_path)
            self.assertEqual(metrics["trade_count"], 3)
            self.assertEqual(metrics["total_profit"], 9.0)
            self.assertAlmostEqual(metrics["win_rate_percent"], 100 / 3)
            self.assertEqual(metrics["average_profit"], 3.0)

            with duckdb.connect(str(database_path), read_only=True) as connection:
                self.assertEqual(
                    connection.execute("SELECT COUNT(*) FROM dim_symbols").fetchone()[0],
                    2,
                )


if __name__ == "__main__":
    unittest.main()

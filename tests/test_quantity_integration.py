"""Integration tests for quantity standardisation.

Verify BRD R5 compliance through the ingestion pipeline.
All test records are synthetic.
"""

import pandas as pd
import pytest

from pipeline.ingest import ingest_client_files


def test_quantity_standardisation_in_pipeline(tmp_path):
    """Verify conversion, quarantine and reconciliation."""

    raw_dir = tmp_path / "client"
    clean_dir = tmp_path / "clean"

    raw_dir.mkdir()

    # Synthetic base transaction.
    base_row = {
        "TXN_DATE": "2026-01-10",
        "TYPE": "PURCHASE",
        "PARTY_CODE": "F001",
        "PARTY_NAME": "SYNTHETIC_NAME",
        "MOBILE": "",
        "VILLAGE": "",
        "VARIETY": "LOCAL",
        "GRADE": "1st",
        "RATE": 20,
        "AMOUNT": "",
        "MARKET": "Kolar yard",
        "PAY_DATE": "2026-01-12",
        "REMARKS": "",
        "REJECT_PCT": "10%",
        "TRUCK_NO": "",
    }

    # Transaction ID, quantity and source unit.
    test_cases = [
        ("KF9001", 10, "Crates"),
        ("KF9002", 100, "Kg"),
        ("KF9003", 2, "Qtl"),
        ("KF9004", -10, "Kg"),
        ("KF9005", 0, "Crates"),
        ("KF9006", 10, "Grams"),
        ("KF9007", "abc", "Kg"),
        ("KF9008", None, "Kg"),
        ("KF9009", float("inf"), "Kg"),
        ("KF9010", 10, None),
    ]

    rows = [
        {
            **base_row,
            "TXN_NO": txn_no,
            "QTY": qty,
            "UNIT": unit,
        }
        for txn_no, qty, unit in test_cases
    ]

    pd.DataFrame(rows).to_csv(
        raw_dir / "KFA_trades_2026_01.csv",
        index=False,
    )

    # Run the actual ingestion pipeline.
    clean, quarantine, recon = ingest_client_files(
        raw_dir, clean_dir
    )

    # Verify loaded and quarantined counts.
    assert len(clean) == 3
    assert len(quarantine) == 7

    # Verify converted quantities.
    clean = clean.set_index("txn_no")

    expected_quantities = {
        "KF9001": 150.0,
        "KF9002": 100.0,
        "KF9003": 200.0,
    }

    for txn_no, expected_qty in expected_quantities.items():

        assert clean.loc[txn_no, "qty_kg"] == pytest.approx(
            expected_qty
        )

        assert clean.loc[txn_no, "good_qty_kg"] == pytest.approx(
            expected_qty * 0.90
        )

        assert clean.loc[txn_no, "rejected_qty_kg"] == pytest.approx(
            expected_qty * 0.10
        )

    # Verify conversion reasons.
    assert "QTY_CRATES_TO_KG" in clean.loc[
        "KF9001", "correction_reasons"
    ]

    assert "QTY_QTL_TO_KG" in clean.loc[
        "KF9003", "correction_reasons"
    ]

    assert "QTY_" not in clean.loc[
        "KF9002", "correction_reasons"
    ]

    # Verify quarantine reasons.
    assert set(quarantine["reason"]) == {
        "INVALID_QTY_UNIT"
    }

    assert set(quarantine["txn_no"]) == {
        "KF9004",
        "KF9005",
        "KF9006",
        "KF9007",
        "KF9008",
        "KF9009",
        "KF9010",
    }

    # Verify transaction reconciliation.
    assert int(recon["raw_rows"].sum()) == 10

    assert int(recon["quarantined"].sum()) == 7

    loaded_count = (
        recon["loaded_clean"].sum()
        + recon["loaded_with_correction"].sum()
    )

    assert int(loaded_count) == 3

    assert int(loaded_count) + len(quarantine) == 10

    # Verify clean output files.
    assert (
        clean_dir / "transactions_clean.parquet"
    ).exists()

    assert (
        clean_dir / "quarantined_rows.parquet"
    ).exists()

    assert (
        clean_dir / "reconciliation_log.parquet"
    ).exists()